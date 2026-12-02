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
 * Surrogates are deterministic: HMAC-SHA256(key, category \0 term) truncated to
 * 8 hex, prefixed with the category. Determinism keeps the prompt prefix
 * byte-stable across turns, so provider prompt caching is unaffected, and it
 * makes the redaction idempotent.
 *
 * Private IPv4 addresses are rewritten arithmetically (octets 3 and 4 kept,
 * octets 1 and 2 replaced by a range marker plus the original second octet),
 * so they restore without any stored mapping.
 *
 * Restore lives in the sibling hooks (message_end, tool_call) — Phase 2.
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
const DEFAULT_KEY_PATH = "/project/.pi/redaction/key";
const DEFAULT_LOG_PATH = "/project/.pi/redaction/log.jsonl";

export type Category = "org" | "proj" | "host" | "net";
export type Mode = "off" | "log" | "on";

const CATEGORIES: Category[] = ["org", "proj", "host", "net"];

export interface ScopeTerm {
    category: Category;
    term: string;
    caseSensitive: boolean;
}

export interface Hit {
    where: string;
    kind: string;
    real: string;
    surrogate: string;
}

export interface Cfg {
    mode: Mode;
    scopePath: string;
    terms: ScopeTerm[];
    /** canonical term -> surrogate */
    toSurrogate: Map<string, string>;
    /** surrogate -> real term (first listed spelling wins) */
    fromSurrogate: Map<string, string>;
    surrogateWidth: number;
    warnings: string[];
}

// --- scope parsing --------------------------------------------------------

export function parseScope(text: string, source: string): ScopeTerm[] {
    const out: ScopeTerm[] = [];
    const seen = new Map<string, string>();

    text.split("\n").forEach((line, i) => {
        const trimmed = line.trim();
        if (!trimmed || trimmed.startsWith("#")) return;

        const parts = trimmed.split("|").map((p) => p.trim());
        if (parts.length < 2) {
            throw new Error(
                `${source}:${i + 1}: expected "category | term | flags", got ${JSON.stringify(trimmed)}`,
            );
        }
        const category = parts[0].toLowerCase() as Category;
        if (!CATEGORIES.includes(category)) {
            throw new Error(
                `${source}:${i + 1}: unknown category ${JSON.stringify(parts[0])} (org|proj|host|net)`,
            );
        }
        const term = parts[1];
        if (!term) throw new Error(`${source}:${i + 1}: empty term`);

        const flags = (parts[2] ?? "").toLowerCase().split(/[,\s]+/).filter(Boolean);
        const caseSensitive = flags.includes("case_sensitive");

        // Two spellings that canonicalise to the same key share one surrogate;
        // keep the first spelling for restoring.
        const key = canonicalTerm({ category, term, caseSensitive });
        if (seen.has(key)) return;
        seen.set(key, term);

        out.push({ category, term, caseSensitive });
    });

    return out;
}

function canonicalTerm(t: ScopeTerm): string {
    return `${t.category}\u0000${t.caseSensitive ? t.term : t.term.toLowerCase()}`;
}

// --- surrogates -----------------------------------------------------------

const SURROGATE_TOKEN = /^(?:org|proj|host|net)-[0-9a-f]{8,32}$/;

export function isSurrogate(s: string): boolean {
    return SURROGATE_TOKEN.test(s);
}

function hmacHex(key: Buffer, value: string, width: number): string {
    return createHmac("sha256", key).update(value).digest("hex").slice(0, width);
}

/**
 * Build term <-> surrogate maps. Width starts at 8 hex (32 bits) per C1 and
 * widens deterministically if two terms in the same category collide, so a
 * collision can never silently restore the wrong value.
 */
export function buildSurrogates(
    key: Buffer,
    terms: ScopeTerm[],
    warnings: string[],
): { toSurrogate: Map<string, string>; fromSurrogate: Map<string, string>; width: number } {
    let width = 8;

    for (let attempt = 0; attempt < 4; attempt++) {
        const toSurrogate = new Map<string, string>();
        const buckets = new Map<string, string[]>();

        for (const t of terms) {
            const canonical = canonicalTerm(t);
            const surrogate = `${t.category}-${hmacHex(key, canonical, width)}`;
            toSurrogate.set(canonical, surrogate);
            const bucket = buckets.get(surrogate) ?? [];
            bucket.push(canonical);
            buckets.set(surrogate, bucket);
        }

        const collisions = [...buckets.entries()].filter(([, list]) => list.length > 1);
        if (collisions.length === 0) {
            const fromSurrogate = new Map<string, string>();
            terms.forEach((t) => {
                const surrogate = toSurrogate.get(canonicalTerm(t))!;
                if (!fromSurrogate.has(surrogate)) fromSurrogate.set(surrogate, t.term);
            });
            return { toSurrogate, fromSurrogate, width };
        }

        warnings.push(
            `surrogate collision at ${width} hex for ${collisions
                .map(([sur, list]) => `${sur} (${list.length} terms)`)
                .join(", ")}; widening`,
        );
        width += 4;
    }

    throw new Error("surrogate collision could not be resolved after widening to 20 hex");
}

// --- private IPv4 arithmetic ---------------------------------------------

interface Range {
    marker: number;
    first: number;
    /** inclusive second-octet bounds; null means "any second octet" */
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

/** private dotted quad -> surrogate dotted quad (reversible, no storage) */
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

/** surrogate dotted quad -> private dotted quad */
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
    surrogate: string;
    real: string;
    kind: string;
}

/** A match must start and end at a non-identifier boundary. `/`, `.`, `-` and
 *  `:` all count as boundaries, so `/lab/playground/` and `seller.x402.local`
 *  match, while `playgrounds` does not. */
function isBounded(text: string, start: number, end: number): boolean {
    const before = start > 0 ? text[start - 1] : "";
    const after = end < text.length ? text[end] : "";
    return !(before && BINDING.test(before)) && !(after && BINDING.test(after));
}

function occupied(spans: Span[], start: number, end: number): boolean {
    return spans.some((s) => !(end <= s.start || start >= s.end));
}

export function redactText(text: string, cfg: Cfg, where: string): { out: string; hits: Hit[] } {
    if (!text) return { out: text, hits: [] };

    const spans: Span[] = [];
    const hits: Hit[] = [];

    // 1. Private IPv4 / CIDR first: the arithmetic surrogate claims the span so
    //    a broader scope term cannot swallow it.
    for (const match of text.matchAll(IPV4_CIDR)) {
        const value = match[0];
        const start = match.index ?? 0;
        const end = start + value.length;
        if (occupied(spans, start, end)) continue;

        const [address, prefix] = value.split("/");
        const surrogate = ipToSurrogate(address);
        if (!surrogate) continue;

        spans.push({
            start,
            end,
            surrogate: prefix ? `${surrogate}/${prefix}` : surrogate,
            real: value,
            kind: "net",
        });
    }

    // 2. Scope terms, longest first, so `playground-tooling` wins over
    //    `playground`.
    const ordered = [...cfg.terms].sort((a, b) => b.term.length - a.term.length);

    for (const term of ordered) {
        if (isSurrogate(term.term)) continue;

        const haystack = term.caseSensitive ? text : text.toLowerCase();
        const needle = term.caseSensitive ? term.term : term.term.toLowerCase();
        const surrogate = cfg.toSurrogate.get(canonicalTerm(term));
        if (!surrogate) continue;

        let index = haystack.indexOf(needle);
        while (index !== -1) {
            const end = index + needle.length;
            const matched = text.slice(index, end);
            if (!occupied(spans, index, end) && isBounded(text, index, end) && !isSurrogate(matched)) {
                spans.push({ start: index, end, surrogate, real: matched, kind: term.category });
            }
            index = haystack.indexOf(needle, index + 1);
        }
    }

    if (spans.length === 0) return { out: text, hits };

    spans.sort((a, b) => a.start - b.start);
    let out = "";
    let cursor = 0;
    for (const span of spans) {
        out += text.slice(cursor, span.start) + span.surrogate;
        cursor = span.end;
        hits.push({ where, kind: span.kind, real: span.real, surrogate: span.surrogate });
    }
    out += text.slice(cursor);

    return { out, hits };
}

// --- payload rewriting ----------------------------------------------------

function redactString(
    value: string,
    cfg: Cfg,
    where: string,
    hits: Hit[],
): string {
    const result = redactText(value, cfg, where);
    hits.push(...result.hits);
    return result.out;
}

/**
 * Rewrite the provider payload. Handles the OpenAI-compatible shape pi uses
 * (`messages[]` with string content or content blocks, plus
 * `tool_calls[].function.arguments`), and the Anthropic shape defensively
 * (`system` as text blocks). Tool schemas are validated, never rewritten:
 * redacting a tool description breaks tool use.
 */
export function redactPayload(
    payload: unknown,
    cfg: Cfg,
): { payload: unknown; hits: Hit[]; warnings: string[] } {
    const hits: Hit[] = [];
    const warnings: string[] = [];

    if (!payload || typeof payload !== "object") return { payload, hits, warnings };

    const root = structuredClone(payload) as Record<string, unknown>;

    // Returns the redacted value: content is a string in the OpenAI shape and a
    // block array in both shapes, and tool results nest one inside the other.
    const walkContent = (content: unknown, where: string): unknown => {
        if (typeof content === "string") {
            return redactString(content, cfg, where, hits);
        }
        if (!Array.isArray(content)) return content;
        content.forEach((block, i) => {
            if (!block || typeof block !== "object") return;
            const b = block as Record<string, unknown>;
            if (typeof b.text === "string") {
                b.text = redactString(b.text, cfg, `${where}[${i}].text`, hits);
            }
            if (typeof b.content === "string" || Array.isArray(b.content)) {
                b.content = walkContent(b.content, `${where}[${i}].content`);
            }
        });
        return content;
    };

    const messages = root.messages;
    if (Array.isArray(messages)) {
        messages.forEach((message, i) => {
            if (!message || typeof message !== "object") return;
            const m = message as Record<string, unknown>;
            const where = `messages[${i}]`;

            if (typeof m.content === "string") {
                m.content = redactString(m.content, cfg, `${where}.content`, hits);
            } else {
                walkContent(m.content, `${where}.content`);
            }

            const toolCalls = m.tool_calls;
            if (Array.isArray(toolCalls)) {
                toolCalls.forEach((call, j) => {
                    const fn = (call as Record<string, unknown>)?.function as
                        | Record<string, unknown>
                        | undefined;
                    if (fn && typeof fn.arguments === "string") {
                        fn.arguments = redactString(
                            fn.arguments,
                            cfg,
                            `${where}.tool_calls[${j}].function.arguments`,
                            hits,
                        );
                    }
                });
            }
        });
    }

    if (Array.isArray(root.system)) {
        walkContent(root.system, "system");
    }

    // Tool schemas: validate only. A redacted description breaks tool use, so a
    // match here is a warning the operator must resolve by renaming the tool.
    if (Array.isArray(root.tools)) {
        root.tools.forEach((tool, i) => {
            const fn = (tool as Record<string, unknown>)?.function as
                | Record<string, unknown>
                | undefined;
            if (!fn) return;
            for (const field of ["name", "description"] as const) {
                const value = fn[field];
                if (typeof value !== "string") continue;
                const probe = redactText(value, cfg, `tools[${i}].function.${field}`);
                if (probe.hits.length > 0) {
                    warnings.push(
                        `tools[${i}].function.${field} contains a scope term ` +
                            `(${probe.hits.map((h) => h.kind).join(", ")}); schemas are not ` +
                            `rewritten — rename the tool instead`,
                    );
                }
            }
        });
    }

    return { payload: root, hits, warnings };
}

// --- config ---------------------------------------------------------------

function envMode(): Mode {
    const raw = (process.env.PI_REDACT_MODE ?? "log").trim().toLowerCase();
    if (raw === "off" || raw === "log" || raw === "on") return raw;
    return "log";
}

export function loadConfig(overrides: Partial<Pick<Cfg, "scopePath" | "mode">> = {}): Cfg | null {
    const warnings: string[] = [];
    const scopePath = overrides.scopePath ?? process.env.PI_REDACT_SCOPE ?? DEFAULT_SCOPE_PATH;
    const mode = overrides.mode ?? envMode();

    if (!existsSync(scopePath)) {
        warnings.push(`scope file not found: ${scopePath} — redaction is OFF`);
        return null;
    }

    const terms = parseScope(readFileSync(scopePath, "utf8"), scopePath);

    const keyPath = process.env.PI_REDACT_KEYFILE ?? DEFAULT_KEY_PATH;
    let key: Buffer;
    if (existsSync(keyPath)) {
        key = Buffer.from(readFileSync(keyPath, "utf8").trim(), "hex");
        if (key.length !== 32) throw new Error(`${keyPath}: expected 64 hex characters`);
    } else {
        // C3: a regenerated key makes every historical surrogate in the
        // transcript unmappable. Say so loudly rather than quietly resetting.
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

    if (terms.length === 0) warnings.push(`${scopePath} has no terms — every lookup is a no-op`);

    return {
        mode,
        scopePath,
        terms,
        toSurrogate,
        fromSurrogate,
        surrogateWidth: width,
        warnings,
    };
}

/**
 * PI_REDACT_DUMP=<path>: append the exact payload this handler hands to the
 * provider. Verification aid — a probe registered in another extension sees
 * only the pre-redaction payload, so this is the authoritative record of what
 * went on the wire. Off unless the env var is set.
 */
function dumpIfAsked(payload: unknown): void {
    const path = process.env.PI_REDACT_DUMP;
    if (!path) return;
    try {
        appendFileSync(path, JSON.stringify(payload) + "\n");
    } catch (error) {
        warn(`PI_REDACT_DUMP failed: ${(error as Error).message}`);
    }
}

function logHits(cfg: Cfg, hits: Hit[]): void {
    const path = process.env.PI_REDACT_LOG ?? DEFAULT_LOG_PATH;
    mkdirSync(dirname(path), { recursive: true });
    const ts = new Date().toISOString();
    const lines = hits.map((h) =>
        JSON.stringify({ ts, mode: cfg.mode, where: h.where, kind: h.kind, real: h.real, surrogate: h.surrogate }),
    );
    appendFileSync(path, lines.join("\n") + "\n");
}

// --- extension ------------------------------------------------------------

/** Extension diagnostics go to stderr; stdout is reserved for the protocol. */
function warn(message: string): void {
    console.error(`[redact-scope] ${message}`);
}

export default function (pi: ExtensionAPI) {
    let cfg: Cfg | null = null;
    let announced = false;

    try {
        cfg = loadConfig();
        cfg?.warnings.forEach(warn);
    } catch (error) {
        warn(`disabled: ${(error as Error).message}`);
        cfg = null;
    }

    pi.on("before_provider_request", (event) => {
        if (!cfg || cfg.mode === "off" || cfg.terms.length === 0) return undefined;

        const { payload, hits, warnings } = redactPayload(event.payload, cfg);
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
                terms: cfg.terms.length,
                surrogateWidth: cfg.surrogateWidth,
                warnings: cfg.warnings,
            },
            null,
            2,
        ),
    );
}

/** Count bounded occurrences of a raw term. Used by the replay harness so leak
 *  detection uses exactly the matcher's boundary rules instead of a copy. */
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
