/**
 * redact-scope: wire-level redaction of enumerated internal identifiers.
 *
 * Threat model: a compromised, curious, or breaching provider reading the
 * request body. We rewrite the provider payload so no enumerated identifier
 * (company, project, internal host, private network) appears on the wire. The
 * local transcript keeps real values: redaction happens in
 * `before_provider_request`, after pi has built the payload from the real
 * conversation.
 *
 * Non-goals: prompt injection, exfiltration by a steered agent, egress control,
 * non-text content (images), unlisted identifiers, provider correlation, and
 * training exclusion (that is a contract question, not a technical one).
 *
 * Modes (PI_REDACT_MODE):
 *   off  no-op
 *   log  DRY RUN — compute and log what would be redacted, forward the payload
 *        UNREDACTED, and say so loudly. Default, so a review happens first.
 *   on   replace the payload with the redacted one
 *
 * Scope entries are literals or regexes (`/pattern/flags`). Surrogates are
 * deterministic: literals hash the term with its category, regex matches hash
 * the matched SUBSTRING (so `playground-prod` and `playground-dev` differ but
 * stay stable). Literal surrogates are recomputable from the scope file; regex
 * surrogates are persisted to `matches.jsonl` because their reverse map is
 * unbounded.
 *
 * Private IPv4 addresses are rewritten arithmetically (octets 3 and 4 kept,
 * octets 1 and 2 replaced by a range marker plus the original second octet),
 * so they restore without any stored mapping.
 */

import { createHmac, randomBytes } from "node:crypto";
import {
    appendFileSync,
    chmodSync,
    existsSync,
    mkdirSync,
    readFileSync,
    writeFileSync,
} from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const DEFAULT_SCOPE_PATH = "/project/.pi/redaction/scope.txt";
const DEFAULT_ALLOW_PATH = "/project/.pi/redaction/allow.txt";
const DEFAULT_MATCHES_PATH = "/project/.pi/redaction/matches.jsonl";
const DEFAULT_KEY_PATH = "/project/.pi/redaction/key";
const DEFAULT_LOG_PATH = "/project/.pi/redaction/log.jsonl";

/** Seed written when allow.txt does not exist yet. Never overwritten. */
const ALLOW_SEED = `# Never redact these, even when a scope pattern matches them.
# Same syntax as scope.txt: category | pattern | flags
# Generic container plumbing the model needs to reason about; nothing internal
# is leaked by leaving these alone.
host | host.docker.internal
host | host.containers.internal
`;

export type Category = "org" | "proj" | "host" | "net";
export type Mode = "off" | "log" | "on";
export type MatchKind = "literal" | "regex";

const CATEGORIES: Category[] = ["org", "proj", "host", "net"];

// --- safety rails ---------------------------------------------------------

const MAX_PATTERN_LENGTH = 200;
const MAX_REGEX_ENTRIES = 50;
const MIN_REGEX_MATCH_LENGTH = 4;
const DEFAULT_REGEX_BUDGET_MS = 50;

/** `(\w+)+` and friends: a quantified group that is itself quantified. */
const NESTED_QUANTIFIER = /\([^()]*[+*][^()]*\)\s*[+*{]/;
/** Whole-pattern wildcards with no length companion. */
const BARE_WILDCARDS = new Set(["\\w+", ".*", "\\s+", ".*?"]);

export interface ScopeEntry {
    category: Category;
    kind: MatchKind;
    /** literal text, or the regex body without delimiters */
    pattern: string;
    /** flags column as written */
    flags: string;
    caseSensitive: boolean;
    /** position in the file, used as the last-resort tie-break */
    order: number;
    source: string;
    line: number;
}

export interface Hit {
    where: string;
    kind: string;
    via: MatchKind | "net";
    real: string;
    surrogate: string;
}

export interface Cfg {
    mode: Mode;
    scopePath: string;
    allowPath: string;
    matchesPath: string;
    terms: ScopeEntry[];
    allow: ScopeEntry[];
    /** canonical literal -> surrogate */
    toSurrogate: Map<string, string>;
    /** surrogate -> real value (literals + persisted regex matches) */
    fromSurrogate: Map<string, string>;
    /** surrogates already present in matches.jsonl (avoids duplicate appends) */
    persisted: Set<string>;
    surrogateWidth: number;
    regexCount: number;
    /** per-request regex time budget in ms */
    regexBudgetMs: number;
    warnings: string[];
}

/** Per-redaction-pass state: regex budget and new regex matches to persist. */
export interface Ctx {
    startedAt: number;
    deadline: number;
    budgetExceeded: boolean;
    pending: Map<string, string>;
    warnings: string[];
}

export function newCtx(cfg: Cfg): Ctx {
    const startedAt = Date.now();
    return {
        startedAt,
        deadline: startedAt + cfg.regexBudgetMs,
        // A zero budget means "no regexes at all", not "maybe one".
        budgetExceeded: cfg.regexBudgetMs <= 0,
        pending: new Map(),
        warnings: [],
    };
}

// --- parsing --------------------------------------------------------------

function splitPattern(raw: string): { kind: MatchKind; body: string; flags: string } {
    // `/.../` is a regex; split at the LAST slash so patterns may contain `/`.
    if (raw.startsWith("/") && raw.lastIndexOf("/") > 0) {
        const end = raw.lastIndexOf("/");
        return { kind: "regex", body: raw.slice(1, end), flags: raw.slice(end + 1) };
    }
    return { kind: "literal", body: raw, flags: "" };
}

function validateRegex(entry: Pick<ScopeEntry, "pattern" | "source" | "line">): void {
    const { pattern, source, line } = entry;
    const where = `${source}:${line}`;

    if (pattern.length > MAX_PATTERN_LENGTH) {
        throw new Error(
            `${where}: regex is ${pattern.length} characters (max ${MAX_PATTERN_LENGTH})`,
        );
    }
    if (NESTED_QUANTIFIER.test(pattern)) {
        throw new Error(
            `${where}: nested quantifier ${JSON.stringify(pattern)} is a ReDoS risk; ` +
                `rewrite it with an explicit length bound`,
        );
    }
    if (BARE_WILDCARDS.has(pattern.trim())) {
        throw new Error(
            `${where}: bare ${JSON.stringify(pattern)} has no length constraint and would ` +
                `match ordinary text; add a bound such as [a-z0-9-]{4,}`,
        );
    }
}

/** Parse a scope or allow file. Regex entries that fail a safety rail abort the
 *  load rather than degrading silently. */
export function parseEntries(text: string, source: string): ScopeEntry[] {
    const out: ScopeEntry[] = [];

    text.split("\n").forEach((line, i) => {
        const trimmed = line.trim();
        if (!trimmed || trimmed.startsWith("#")) return;

        // `|` separates fields, but regex bodies legitimately contain it
        // (`/(internal|corp)$/`). So: the category is everything before the FIRST
        // pipe, and for a regex the pattern runs to the LAST slash on the line.
        // Literals have no such delimiter, so they use the last pipe as the flag
        // separator — which means a literal cannot contain a pipe.
        const firstPipe = trimmed.indexOf("|");
        if (firstPipe < 0) {
            throw new Error(`${source}:${i + 1}: expected "category | pattern | flags"`);
        }
        const category = trimmed.slice(0, firstPipe).trim().toLowerCase() as Category;
        if (!CATEGORIES.includes(category)) {
            throw new Error(
                `${source}:${i + 1}: unknown category ${JSON.stringify(trimmed.slice(0, firstPipe))}`,
            );
        }
        const rest = trimmed.slice(firstPipe + 1).trim();

        let split: { kind: MatchKind; body: string; flags: string };
        if (rest.startsWith("/")) {
            const lastSlash = rest.lastIndexOf("/");
            if (lastSlash <= 0) {
                throw new Error(`${source}:${i + 1}: regex is missing its closing slash`);
            }
            split = {
                kind: "regex",
                body: rest.slice(1, lastSlash),
                flags: rest.slice(lastSlash + 1).trim(),
            };
            if (split.flags.includes("|")) {
                throw new Error(`${source}:${i + 1}: unexpected "|" after the regex flags`);
            }
        } else {
            const parts = rest.split("|").map((p) => p.trim());
            split = { kind: "literal", body: parts[0], flags: (parts[1] ?? "").trim() };
            if (parts.length > 2) {
                throw new Error(`${source}:${i + 1}: too many fields (literals cannot contain "|")`);
            }
        }
        if (!split.body) throw new Error(`${source}:${i + 1}: empty pattern`);

        const flags = split.flags;
        // "im", "i,m" and "i m" all mean the same thing; words like
        // case_sensitive are kept whole while bare tokens are split per char.
        const flagList = flags
            .toLowerCase()
            .split(/[,\s]+/)
            .filter(Boolean)
            .flatMap((token) => (token === "case_sensitive" ? [token] : token.split("")))
            .filter(Boolean);

        if (split.kind === "literal") {
            if (flagList.some((f) => !["case_sensitive"].includes(f))) {
                throw new Error(
                    `${source}:${i + 1}: literals accept only the case_sensitive flag (got ${flags})`,
                );
            }
            out.push({
                category,
                kind: "literal",
                pattern: split.body,
                flags,
                caseSensitive: flagList.includes("case_sensitive"),
                order: out.length,
                source,
                line: i + 1,
            });
            return;
        }

        const jsFlags = flagList.filter((f) => f !== "case_sensitive");
        const bad = jsFlags.filter((f) => !["i", "m", "s", "u"].includes(f));
        if (bad.length > 0) {
            throw new Error(
                `${source}:${i + 1}: unsupported regex flag(s) ${bad.join(", ")} ` +
                    `(allowed: i, m, s, u, case_sensitive)`,
            );
        }

        // Regexes are case-insensitive unless the entry opts out.
        const effective = new Set(jsFlags);
        if (flagList.includes("case_sensitive")) effective.delete("i");
        else effective.add("i");
        const effectiveFlags = [...effective].sort().join("");

        const entry: ScopeEntry = {
            category,
            kind: "regex",
            pattern: split.body,
            flags: effectiveFlags,
            caseSensitive: flagList.includes("case_sensitive"),
            order: out.length,
            source,
            line: i + 1,
        };
        validateRegex(entry);
        try {
            new RegExp(entry.pattern, entry.flags.replace(/[gyms]/g, "") + "g");
        } catch (error) {
            throw new Error(`${source}:${i + 1}: invalid regex: ${(error as Error).message}`);
        }
        out.push(entry);
    });

    const regexCount = out.filter((e) => e.kind === "regex").length;
    if (regexCount > MAX_REGEX_ENTRIES) {
        // Loud, not fatal: the operator may have a reason.
        console.error(
            `[redact-scope] WARNING ${source}: ${regexCount} regex entries (soft cap ` +
                `${MAX_REGEX_ENTRIES}); matching cost grows with each one`,
        );
    }

    return out;
}

// --- literals and their surrogates ---------------------------------------

function canonicalLiteral(entry: ScopeEntry): string {
    return `${entry.category}\u0000${
        entry.caseSensitive ? entry.pattern : entry.pattern.toLowerCase()
    }`;
}

const SURROGATE_TOKEN = /^(?:org|proj|host|net)-[0-9a-f]{8,32}$/;

export function isSurrogate(s: string): boolean {
    return SURROGATE_TOKEN.test(s);
}

function hmacHex(key: Buffer, value: string, width: number): string {
    return createHmac("sha256", key).update(value).digest("hex").slice(0, width);
}

export function buildSurrogates(
    key: Buffer,
    entries: ScopeEntry[],
    warnings: string[],
): { toSurrogate: Map<string, string>; fromSurrogate: Map<string, string>; width: number } {
    const literals = entries.filter((e) => e.kind === "literal");
    let width = 8;

    for (let attempt = 0; attempt < 4; attempt++) {
        const toSurrogate = new Map<string, string>();
        const buckets = new Map<string, string[]>();

        for (const entry of literals) {
            const canonical = canonicalLiteral(entry);
            const surrogate = `${entry.category}-${hmacHex(key, canonical, width)}`;
            toSurrogate.set(canonical, surrogate);
            const bucket = buckets.get(surrogate) ?? [];
            bucket.push(canonical);
            buckets.set(surrogate, bucket);
        }

        const collisions = [...buckets.entries()].filter(([, list]) => list.length > 1);
        if (collisions.length === 0) {
            const fromSurrogate = new Map<string, string>();
            literals.forEach((entry) => {
                const surrogate = toSurrogate.get(canonicalLiteral(entry))!;
                if (!fromSurrogate.has(surrogate)) fromSurrogate.set(surrogate, entry.pattern);
            });
            return { toSurrogate, fromSurrogate, width };
        }

        warnings.push(
            `literal surrogate collision at ${width} hex ` +
                `(${collisions.map(([sur]) => sur).join(", ")}); widening`,
        );
        width += 4;
    }

    throw new Error("literal surrogate collision could not be resolved after widening");
}

/**
 * Regex surrogates hash the matched substring, so distinct matches get distinct
 * values. If the 8-hex value is already taken by a *different* real value, the
 * width widens deterministically rather than restoring the wrong text later.
 */
function regexSurrogate(cfg: Cfg, key: Buffer, entry: ScopeEntry, matched: string): string {
    for (const width of [8, 12, 16, 20]) {
        const candidate = `${entry.category}-${hmacHex(key, matched, width)}`;
        const known = cfg.fromSurrogate.get(candidate);
        if (known === undefined || known === matched) {
            cfg.fromSurrogate.set(candidate, matched);
            return candidate;
        }
    }
    throw new Error(`regex surrogate for ${JSON.stringify(matched)} collides at 20 hex`);
}

// --- private IPv4 arithmetic ---------------------------------------------

interface Range {
    marker: number;
    first: number;
    second: [number, number] | null;
    name: string;
}

const PRIVATE_RANGES: Range[] = [
    { marker: 203, first: 10, second: null, name: "10/8" },
    { marker: 198, first: 172, second: [16, 31], name: "172.16/12" },
    { marker: 196, first: 192, second: [168, 168], name: "192.168/16" },
    { marker: 197, first: 100, second: [64, 127], name: "100.64/10" },
];

function parseIPv4(text: string): number[] | null {
    const parts = text.split(".");
    if (parts.length !== 4) return null;
    const octets = parts.map((p) => Number(p));
    if (octets.some((o) => !Number.isInteger(o) || o < 0 || o > 255)) return null;
    if (parts.some((p) => p.length > 1 && p.startsWith("0"))) return null;
    return octets;
}

export function ipToSurrogate(dotted: string): string | null {
    const octets = parseIPv4(dotted);
    if (!octets) return null;
    const [a, b, c, d] = octets;
    const range = PRIVATE_RANGES.find(
        (r) => r.first === a && (r.second === null || (b >= r.second[0] && b <= r.second[1])),
    );
    if (!range) return null;
    return `${range.marker}.${b}.${c}.${d}`;
}

export function surrogateToIp(dotted: string): string | null {
    const octets = parseIPv4(dotted);
    if (!octets) return null;
    const [a, b, c, d] = octets;
    const range = PRIVATE_RANGES.find((r) => r.marker === a);
    if (!range) return null;
    return `${range.first}.${b}.${c}.${d}`;
}

// --- matching -------------------------------------------------------------

const BINDING = /[A-Za-z0-9_]/;
const IPV4_CIDR = /\b(?:\d{1,3}\.){3}\d{1,3}(?:\/\d{1,2})?\b/g;

interface Span {
    start: number;
    end: number;
    real: string;
    surrogate: string;
    kind: string;
    via: MatchKind | "net";
}

function isBounded(text: string, start: number, end: number): boolean {
    const before = start > 0 ? text[start - 1] : "";
    const after = end < text.length ? text[end] : "";
    return !(before && BINDING.test(before)) && !(after && BINDING.test(after));
}

function overlaps(spans: Span[], start: number, end: number): boolean {
    return spans.some((s) => !(end <= s.start || start >= s.end));
}

/** All occurrences of one entry, without overlap resolution. Overlap and
 *  allowlist vetoes are applied by the caller so both kinds compete fairly. */
function occurrences(
    text: string,
    entry: ScopeEntry,
    cfg: Cfg,
    ctx: Ctx,
): Array<{ start: number; end: number; real: string }> {
    const found: Array<{ start: number; end: number; real: string }> = [];

    if (entry.kind === "literal") {
        const haystack = entry.caseSensitive ? text : text.toLowerCase();
        const needle = entry.caseSensitive ? entry.pattern : entry.pattern.toLowerCase();
        let index = haystack.indexOf(needle);
        while (index !== -1) {
            const end = index + needle.length;
            if (isBounded(text, index, end) && !isSurrogate(text.slice(index, end))) {
                found.push({ start: index, end, real: text.slice(index, end) });
            }
            index = haystack.indexOf(needle, index + 1);
        }
        return found;
    }

    // Regex: respect the per-request budget. Once it trips, regexes are skipped
    // for the rest of the payload and literals carry on.
    if (ctx.budgetExceeded) return found;
    if (Date.now() > ctx.deadline) {
        ctx.budgetExceeded = true;
        ctx.warnings.push(
            "regex budget exceeded — regexes skipped for this payload, literals only",
        );
        return found;
    }

    const re = new RegExp(entry.pattern, entry.flags.includes("g") ? entry.flags : entry.flags + "g");
    let match: RegExpExecArray | null;
    while ((match = re.exec(text)) !== null) {
        const real = match[0];
        if (real.length === 0) {
            re.lastIndex += 1;
            continue;
        }
        // Short regex matches are noise: `db`, `sql`, a single label.
        if (real.length < MIN_REGEX_MATCH_LENGTH) continue;
        const start = match.index;
        const end = start + real.length;
        if (isSurrogate(real)) continue;
        found.push({ start, end, real });
        if (Date.now() > ctx.deadline) {
            ctx.budgetExceeded = true;
            ctx.warnings.push(
                "regex budget exceeded mid-pattern — regexes skipped for the rest of this payload",
            );
            break;
        }
    }
    return found;
}

/**
 * Redact one string.
 *
 * Resolution order, per the spec:
 *   1. allow.txt spans are removed from consideration entirely
 *   2. private IPv4 arithmetic claims its spans
 *   3. remaining candidates compete by length (longest wins), literals beat
 *      regexes on a tie, then file order
 *
 * A text matched by both a literal and a regex therefore yields ONE surrogate:
 * the literal's, because the literal wins the tie and the regex span overlaps.
 */
export function redactText(
    text: string,
    cfg: Cfg,
    where: string,
    ctx: Ctx = newCtx(cfg),
    key?: Buffer,
): { out: string; hits: Hit[] } {
    if (!text) return { out: text, hits: [] };

    const hits: Hit[] = [];
    const accepted: Span[] = [];

    // 1. allowlist: these spans are never redacted.
    const protectedSpans: Span[] = [];
    for (const entry of cfg.allow) {
        for (const found of occurrences(text, entry, cfg, ctx)) {
            protectedSpans.push({ ...found, surrogate: "", kind: entry.category, via: entry.kind });
        }
    }

    const isProtected = (start: number, end: number): boolean =>
        protectedSpans.some((s) => !(end <= s.start || start >= s.end));

    // 2. private IPv4 / CIDR arithmetic.
    for (const match of text.matchAll(IPV4_CIDR)) {
        const value = match[0];
        const start = match.index ?? 0;
        const end = start + value.length;
        if (overlaps(accepted, start, end) || isProtected(start, end)) continue;
        const [address, prefix] = value.split("/");
        const surrogate = ipToSurrogate(address);
        if (!surrogate) continue;
        accepted.push({
            start,
            end,
            real: value,
            surrogate: prefix ? `${surrogate}/${prefix}` : surrogate,
            kind: "net",
            via: "net",
        });
    }

    // 3. literals and regexes compete on length, then specificity.
    interface Candidate {
        start: number;
        end: number;
        real: string;
        entry: ScopeEntry;
        kindRank: number;
    }
    const candidates: Candidate[] = [];
    for (const entry of cfg.terms) {
        if (entry.kind === "literal" && isSurrogate(entry.pattern)) continue;
        for (const found of occurrences(text, entry, cfg, ctx)) {
            if (isProtected(found.start, found.end)) continue;
            candidates.push({
                ...found,
                entry,
                kindRank: entry.kind === "literal" ? 0 : 1,
            });
        }
    }

    candidates.sort((a, b) => {
        const byLength = b.real.length - a.real.length;
        if (byLength !== 0) return byLength;
        if (a.kindRank !== b.kindRank) return a.kindRank - b.kindRank;
        return a.entry.order - b.entry.order;
    });

    for (const candidate of candidates) {
        if (overlaps(accepted, candidate.start, candidate.end)) continue;

        let surrogate: string | undefined;
        if (candidate.entry.kind === "literal") {
            surrogate = cfg.toSurrogate.get(canonicalLiteral(candidate.entry));
        } else {
            if (!key) {
                throw new Error("regex redaction needs the HMAC key");
            }
            surrogate = regexSurrogate(cfg, key, candidate.entry, candidate.real);
            if (!cfg.persisted.has(surrogate) && !ctx.pending.has(surrogate)) {
                ctx.pending.set(surrogate, candidate.real);
            }
        }
        if (!surrogate) continue;

        accepted.push({
            start: candidate.start,
            end: candidate.end,
            real: candidate.real,
            surrogate,
            kind: candidate.entry.category,
            via: candidate.entry.kind,
        });
    }

    if (accepted.length === 0) return { out: text, hits };

    accepted.sort((a, b) => a.start - b.start);
    let out = "";
    let cursor = 0;
    for (const span of accepted) {
        out += text.slice(cursor, span.start) + span.surrogate;
        cursor = span.end;
        hits.push({
            where,
            kind: span.kind,
            via: span.via,
            real: span.real,
            surrogate: span.surrogate,
        });
    }
    out += text.slice(cursor);

    return { out, hits };
}

// --- payload rewriting ----------------------------------------------------

export function redactPayload(
    payload: unknown,
    cfg: Cfg,
    key?: Buffer,
    ctx: Ctx = newCtx(cfg),
): { payload: unknown; hits: Hit[]; warnings: string[] } {
    const hits: Hit[] = [];
    const warnings: string[] = [];

    if (!payload || typeof payload !== "object") return { payload, hits, warnings };

    const root = structuredClone(payload) as Record<string, unknown>;

    const redactString = (value: string, where: string): string => {
        const result = redactText(value, cfg, where, ctx, key);
        hits.push(...result.hits);
        return result.out;
    };

    const walkContent = (content: unknown, where: string): unknown => {
        if (typeof content === "string") return redactString(content, where);
        if (!Array.isArray(content)) return content;
        content.forEach((block, i) => {
            if (!block || typeof block !== "object") return;
            const b = block as Record<string, unknown>;
            if (typeof b.text === "string") b.text = redactString(b.text, `${where}[${i}].text`);
            if (typeof b.content === "string" || Array.isArray(b.content)) {
                b.content = walkContent(b.content, `${where}[${i}].content`);
            }
        });
        return content;
    };

    if (Array.isArray(root.messages)) {
        root.messages.forEach((message, i) => {
            if (!message || typeof message !== "object") return;
            const m = message as Record<string, unknown>;
            const where = `messages[${i}]`;

            if (typeof m.content === "string") {
                m.content = redactString(m.content, `${where}.content`);
            } else {
                walkContent(m.content, `${where}.content`);
            }

            if (Array.isArray(m.tool_calls)) {
                m.tool_calls.forEach((call, j) => {
                    const fn = (call as Record<string, unknown>)?.function as
                        | Record<string, unknown>
                        | undefined;
                    if (fn && typeof fn.arguments === "string") {
                        fn.arguments = redactString(
                            fn.arguments,
                            `${where}.tool_calls[${j}].function.arguments`,
                        );
                    }
                });
            }
        });
    }

    if (Array.isArray(root.system)) walkContent(root.system, "system");

    // Tool schemas: validate only. Redacting a description breaks tool use.
    if (Array.isArray(root.tools)) {
        root.tools.forEach((tool, i) => {
            const fn = (tool as Record<string, unknown>)?.function as
                | Record<string, unknown>
                | undefined;
            if (!fn) return;
            for (const field of ["name", "description"] as const) {
                const value = fn[field];
                if (typeof value !== "string") continue;
                const probe = redactText(value, cfg, `tools[${i}].function.${field}`, ctx, key);
                if (probe.hits.length > 0) {
                    warnings.push(
                        `tools[${i}].function.${field} contains a scope match ` +
                            `(${probe.hits.map((h) => h.kind).join(", ")}); schemas are not ` +
                            `rewritten — rename the tool instead`,
                    );
                }
            }
        });
    }

    warnings.push(...ctx.warnings);
    persistMatches(cfg, ctx);
    return { payload: root, hits, warnings };
}

// --- regex match persistence ---------------------------------------------

/** Append new regex {surrogate, real} pairs. Append-only so two sessions never
 *  clobber each other's reverse map. */
export function persistMatches(cfg: Cfg, ctx: Ctx): void {
    if (ctx.pending.size === 0) return;
    mkdirSync(dirname(cfg.matchesPath), { recursive: true });
    const lines: string[] = [];
    for (const [surrogate, real] of ctx.pending) lines.push(JSON.stringify({ surrogate, real }));
    appendFileSync(cfg.matchesPath, lines.join("\n") + "\n", { mode: 0o600 });
    try {
        chmodSync(cfg.matchesPath, 0o600);
    } catch {
        /* best effort */
    }
    ctx.pending.clear();
}

export function loadMatches(path: string): Map<string, string> {
    const map = new Map<string, string>();
    if (!existsSync(path)) return map;
    for (const line of readFileSync(path, "utf8").split("\n")) {
        const trimmed = line.trim();
        if (!trimmed) continue;
        try {
            const row = JSON.parse(trimmed) as { surrogate?: string; real?: string };
            if (row.surrogate && typeof row.real === "string") map.set(row.surrogate, row.real);
        } catch {
            /* skip a torn line rather than refuse to boot */
        }
    }
    return map;
}

// --- config ---------------------------------------------------------------

/** Read the HMAC key without generating one. */
export function readKey(): Buffer {
    const path = process.env.PI_REDACT_KEYFILE ?? DEFAULT_KEY_PATH;
    if (!existsSync(path)) throw new Error(`redaction key not found: ${path}`);
    const key = Buffer.from(readFileSync(path, "utf8").trim(), "hex");
    if (key.length !== 32) throw new Error(`${path}: expected 64 hex characters`);
    return key;
}

function envMode(): Mode {
    const raw = (process.env.PI_REDACT_MODE ?? "log").trim().toLowerCase();
    return raw === "off" || raw === "log" || raw === "on" ? raw : "log";
}

export function loadConfig(
    overrides: Partial<Pick<Cfg, "scopePath" | "allowPath" | "matchesPath" | "mode" | "regexBudgetMs">> = {},
): Cfg | null {
    const warnings: string[] = [];
    const scopePath = overrides.scopePath ?? process.env.PI_REDACT_SCOPE ?? DEFAULT_SCOPE_PATH;
    const allowPath = overrides.allowPath ?? process.env.PI_REDACT_ALLOW ?? DEFAULT_ALLOW_PATH;
    const matchesPath =
        overrides.matchesPath ?? process.env.PI_REDACT_MATCHES ?? DEFAULT_MATCHES_PATH;
    const mode = overrides.mode ?? envMode();

    if (!existsSync(scopePath)) {
        warnings.push(`scope file not found: ${scopePath} — redaction is OFF`);
        return null;
    }

    const terms = parseEntries(readFileSync(scopePath, "utf8"), scopePath);
    const regexCount = terms.filter((t) => t.kind === "regex").length;

    // allow.txt: seed once, never overwrite.
    mkdirSync(dirname(allowPath), { recursive: true });
    if (!existsSync(allowPath)) {
        writeFileSync(allowPath, ALLOW_SEED, { mode: 0o600 });
        warnings.push(`seeded ${allowPath} with the container-plumbing allowlist`);
    }
    const allow = parseEntries(readFileSync(allowPath, "utf8"), allowPath);

    const keyPath = process.env.PI_REDACT_KEYFILE ?? DEFAULT_KEY_PATH;
    let key: Buffer;
    if (existsSync(keyPath)) {
        key = readKey();
    } else {
        key = randomBytes(32);
        mkdirSync(dirname(keyPath), { recursive: true });
        writeFileSync(keyPath, key.toString("hex") + "\n", { mode: 0o600 });
        try {
            chmodSync(keyPath, 0o600);
        } catch {
            /* best effort */
        }
        warnings.push(
            `redaction key was MISSING and has been generated at ${keyPath}. ` +
                `Surrogates from earlier sessions can no longer be restored. ` +
                `Mount the key read-only (PI_REDACT_KEYFILE) to avoid this.`,
        );
    }

    const { toSurrogate, fromSurrogate, width } = buildSurrogates(key, terms, warnings);

    // Persisted regex matches join the reverse map. Losing the file has the same
    // consequence as losing the key: historical regex surrogates go unmappable.
    const persistedMap = loadMatches(matchesPath);
    if (!existsSync(matchesPath) && regexCount > 0) {
        warnings.push(
            `regex matches file not found: ${matchesPath}. Regex surrogates from earlier ` +
                `sessions cannot be restored. It is created on first use.`,
        );
    }
    for (const [surrogate, real] of persistedMap) {
        const known = fromSurrogate.get(surrogate);
        if (known !== undefined && known !== real) {
            warnings.push(
                `matches.jsonl maps ${surrogate} to two different values; keeping the first`,
            );
            continue;
        }
        fromSurrogate.set(surrogate, real);
    }

    if (terms.length === 0) warnings.push(`${scopePath} has no entries — every lookup is a no-op`);

    return {
        mode,
        scopePath,
        allowPath,
        matchesPath,
        terms,
        allow,
        toSurrogate,
        fromSurrogate,
        persisted: new Set(persistedMap.keys()),
        surrogateWidth: width,
        regexCount,
        regexBudgetMs: overrides.regexBudgetMs ?? DEFAULT_REGEX_BUDGET_MS,
        warnings,
    };
}

function logHits(cfg: Cfg, hits: Hit[]): void {
    const path = process.env.PI_REDACT_LOG ?? DEFAULT_LOG_PATH;
    mkdirSync(dirname(path), { recursive: true });
    const ts = new Date().toISOString();
    const lines = hits.map((h) =>
        JSON.stringify({
            ts,
            mode: cfg.mode,
            where: h.where,
            kind: h.kind,
            via: h.via,
            real: h.real,
            surrogate: h.surrogate,
        }),
    );
    appendFileSync(path, lines.join("\n") + "\n");
}

// --- extension ------------------------------------------------------------

function warn(message: string): void {
    console.error(`[redact-scope] ${message}`);
}

export default function (pi: ExtensionAPI) {
    let cfg: Cfg | null = null;
    let key: Buffer | null = null;
    let announced = false;

    try {
        cfg = loadConfig();
        if (cfg) key = readKey();
        cfg?.warnings.forEach(warn);
    } catch (error) {
        warn(`disabled: ${(error as Error).message}`);
        cfg = null;
    }

    pi.on("before_provider_request", (event) => {
        if (!cfg || !key || cfg.mode === "off" || cfg.terms.length === 0) return undefined;

        const { payload, hits, warnings } = redactPayload(event.payload, cfg, key);
        warnings.forEach(warn);
        if (hits.length === 0) return undefined;

        if (cfg.mode === "log") {
            logHits(cfg, hits);
            if (!announced) {
                announced = true;
                warn(
                    `PI_REDACT_MODE=log (dry run): ${hits.length} identifier(s) would be ` +
                        `redacted, payload forwarded UNREDACTED. Log: ` +
                        `${process.env.PI_REDACT_LOG ?? DEFAULT_LOG_PATH}`,
                );
            }
            dumpIfAsked(payload);
            return undefined;
        }

        dumpIfAsked(payload);
        return payload;
    });
}

/** PI_REDACT_DUMP=<path>: append the exact payload handed to the provider. */
function dumpIfAsked(payload: unknown): void {
    const path = process.env.PI_REDACT_DUMP;
    if (!path) return;
    try {
        appendFileSync(path, JSON.stringify(payload) + "\n");
    } catch (error) {
        warn(`PI_REDACT_DUMP failed: ${(error as Error).message}`);
    }
}

// --- CLI ------------------------------------------------------------------

function isMain(): boolean {
    const entry = process.argv[1];
    if (!entry) return false;
    try {
        return fileURLToPath(import.meta.url) === resolve(entry);
    } catch {
        return false;
    }
}

if (isMain()) {
    const cfg = loadConfig();
    if (!cfg) {
        console.error("redact-scope: no scope file; nothing to do");
        process.exit(2);
    }
    console.log(
        JSON.stringify(
            {
                mode: cfg.mode,
                scope: cfg.scopePath,
                allow: cfg.allowPath,
                matches: cfg.matchesPath,
                entries: cfg.terms.length,
                literals: cfg.terms.filter((t) => t.kind === "literal").length,
                regexes: cfg.regexCount,
                allowEntries: cfg.allow.length,
                reverseMap: cfg.fromSurrogate.size,
                surrogateWidth: cfg.surrogateWidth,
                warnings: cfg.warnings,
            },
            null,
            2,
        ),
    );
}

/** Count bounded occurrences of a raw string. Shared with the replay harness so
 *  leak detection uses exactly the matcher's boundary rules. */
export function countBoundedOccurrences(text: string, term: string, caseSensitive = false): number {
    if (!term) return 0;
    const haystack = caseSensitive ? text : text.toLowerCase();
    const needle = caseSensitive ? term : term.toLowerCase();
    let count = 0;
    let index = haystack.indexOf(needle);
    while (index !== -1) {
        const end = index + needle.length;
        if (isBounded(text, index, end) && !isSurrogate(text.slice(index, end))) count += 1;
        index = haystack.indexOf(needle, index + 1);
    }
    return count;
}

/** Run one regex scope entry over a text and return its matches. Used by the
 *  replay harness to assert regex patterns leave nothing behind. */
export function regexMatches(text: string, entry: ScopeEntry): string[] {
    const re = new RegExp(entry.pattern, entry.flags.includes("g") ? entry.flags : entry.flags + "g");
    const out: string[] = [];
    let match: RegExpExecArray | null;
    while ((match = re.exec(text)) !== null) {
        if (match[0].length === 0) {
            re.lastIndex += 1;
            continue;
        }
        out.push(match[0]);
    }
    return out;
}
