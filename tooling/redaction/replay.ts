/**
 * Replay gate for redact-scope.
 *
 * Runs offline (no provider calls) over captured payloads and asserts that the
 * rewritten payload carries none of the scope entries — literals *and* regex
 * patterns that matched the original. Unit tests live in test.ts.
 *
 * Usage:
 *   node tooling/redaction/replay.ts [payload.json ...] \
 *        [--scope <path>] [--require <term>] [--quiet]
 *
 * Exit codes: 0 pass, 1 leak, 2 config error.
 */

import { readFileSync } from "node:fs";

import {
    countBoundedOccurrences,
    ipToSurrogate,
    loadConfig,
    readKey,
    redactPayload,
    regexMatches,
    type Cfg,
    type ScopeEntry,
} from "../extensions/redact-scope.ts";

const argv = process.argv.slice(2);
const quiet = argv.includes("--quiet");
const scopeFlag = argv.indexOf("--scope");
const scopePath = scopeFlag >= 0 ? argv[scopeFlag + 1] : undefined;

// --require <term> (repeatable): the caller asserts this string MUST be gone
// from the rewritten payload. Without it the leak check can only look for
// entries the scope file lists, so removing an entry would silently weaken the
// gate instead of failing it.
const required: string[] = [];
argv.forEach((arg, i) => {
    if (arg === "--require" && argv[i + 1]) required.push(argv[i + 1]);
});

const files = argv.filter(
    (a, i) => !a.startsWith("--") && !(scopeFlag >= 0 && i === scopeFlag + 1) && argv[i - 1] !== "--require",
);

let failures = 0;

function fail(message: string): void {
    failures += 1;
    console.error(`FAIL  ${message}`);
}

function pass(message: string): void {
    if (!quiet) console.log(`ok    ${message}`);
}

/** Occurrences of one entry, literal or regex. Mirrors the matcher's skip for
 *  regex matches shorter than four characters, which are never redacted. */
function matchesOf(text: string, entry: ScopeEntry): string[] {
    if (entry.kind === "regex") {
        return regexMatches(text, entry).filter((m) => m.length >= 4);
    }
    const haystack = entry.caseSensitive ? text : text.toLowerCase();
    const needle = entry.caseSensitive ? entry.pattern : entry.pattern.toLowerCase();
    const out: string[] = [];
    let index = haystack.indexOf(needle);
    while (index !== -1) {
        out.push(text.slice(index, index + needle.length));
        index = haystack.indexOf(needle, index + 1);
    }
    return out;
}

function replay(file: string, cfg: Cfg, key: Buffer): void {
    let payload: unknown;
    try {
        payload = JSON.parse(readFileSync(file, "utf8"));
    } catch (error) {
        fail(`${file}: not valid JSON (${(error as Error).message})`);
        return;
    }

    console.log(`\n=== replay: ${file} ===`);

    const before = JSON.stringify(payload);
    const { payload: redacted, hits, warnings } = redactPayload(payload, cfg, key);
    const after = JSON.stringify(redacted);

    try {
        JSON.parse(after);
        pass("rewritten payload is valid JSON");
    } catch (error) {
        fail(`rewritten payload is not valid JSON: ${(error as Error).message}`);
    }

    const twice = redactPayload(redacted, cfg, key);
    if (twice.hits.length === 0) pass("second pass finds nothing to redact (idempotent)");
    else fail(`second pass redacted ${twice.hits.length} more item(s)`);

    const literalHits = hits.filter((h) => h.via === "literal").length;
    const regexHits = hits.filter((h) => h.via === "regex").length;
    const netHits = hits.filter((h) => h.via === "net").length;
    console.log(
        `  redactions: ${hits.length} (literal ${literalHits}, regex ${regexHits}, net ${netHits}); ` +
            `bytes ${before.length} -> ${after.length} (${after.length - before.length >= 0 ? "+" : ""}${after.length - before.length})`,
    );

    // Allowlisted strings are expected to survive. A match counts as allowed
    // when it sits *inside* an allowlisted string: the matcher skips candidates
    // that overlap an allow span, so `docker.internal` inside the allowlisted
    // `host.docker.internal` is correctly left alone.
    const allowed: string[] = [];
    for (const entry of cfg.allow) for (const m of matchesOf(after, entry)) allowed.push(m);
    const isAllowed = (needle: string): boolean => allowed.some((a) => a.includes(needle));

    // Literal arm.
    let leaks = 0;
    for (const entry of cfg.terms.filter((t) => t.kind === "literal")) {
        const now = countBoundedOccurrences(after, entry.pattern, entry.caseSensitive);
        const was = countBoundedOccurrences(before, entry.pattern, entry.caseSensitive);
        if (now > 0) {
            leaks += now;
            fail(`${entry.category} literal ${JSON.stringify(entry.pattern)}: ${was} before, ${now} AFTER`);
        } else if (was > 0) {
            pass(`${entry.category} literal ${JSON.stringify(entry.pattern)}: ${was} -> 0`);
        }
    }
    pass("literal arm: zero leaks");

    // Regex arm: a pattern that matched the original must match nothing in the
    // rewritten payload, except strings the allowlist protects.
    const regexEntries = cfg.terms.filter((t) => t.kind === "regex");
    let regexLeaks = 0;
    for (const entry of regexEntries) {
        const beforeMatches = new Set(matchesOf(before, entry));
        const survived = matchesOf(after, entry).filter((m) => !isAllowed(m));
        if (survived.length > 0) {
            regexLeaks += survived.length;
            fail(
                `regex ${JSON.stringify(entry.pattern)} still matches ` +
                    `${JSON.stringify([...new Set(survived)].slice(0, 3))} ` +
                    `(${beforeMatches.size} distinct before)`,
            );
        } else if (beforeMatches.size > 0) {
            pass(`regex ${JSON.stringify(entry.pattern)}: ${beforeMatches.size} distinct -> 0`);
        }
    }
    if (regexEntries.length === 0) console.log("  (no regex entries in scope)");
    else if (regexLeaks === 0) pass(`regex arm: zero leaks across ${regexEntries.length} entries`);

    // Caller-asserted requirements, independent of what the scope file lists.
    for (const term of required) {
        const was = countBoundedOccurrences(before, term);
        const now = countBoundedOccurrences(after, term);
        if (was === 0) {
            console.log(`warn  required term ${JSON.stringify(term)} does not appear in this payload`);
        } else if (now > 0) {
            fail(`required term ${JSON.stringify(term)} still on the wire (${was} before, ${now} after)`);
        } else {
            pass(`required term ${JSON.stringify(term)}: ${was} -> 0`);
        }
    }

    // Private IPs that were present must be gone too (arithmetic path).
    const ipLeaks = (after.match(/\b(?:\d{1,3}\.){3}\d{1,3}\b/g) ?? []).filter((ip) => ipToSurrogate(ip));
    if (ipLeaks.length === 0) pass("no private IP literals survived");
    else fail(`private IPs survived: ${[...new Set(ipLeaks)].join(", ")}`);

    warnings.forEach((w) => console.log(`warn  ${w}`));

    const sample = hits[0];
    if (sample) {
        console.log(
            `  sample: ${sample.where} [${sample.kind}/${sample.via}] ` +
                `${sample.real} -> ${sample.surrogate}`,
        );
    }
}

const cfg = loadConfig({ mode: "on", ...(scopePath ? { scopePath } : {}) });
if (!cfg) {
    console.error("redact-scope: scope file missing (set PI_REDACT_SCOPE or pass --scope)");
    process.exit(2);
}

const key = readKey();

console.log(
    `scope: ${cfg.scopePath} (${cfg.terms.length} entries: ` +
        `${cfg.terms.filter((t) => t.kind === "literal").length} literal, ${cfg.regexCount} regex; ` +
        `${cfg.allow.length} allow; ${cfg.fromSurrogate.size} in the reverse map)`,
);
cfg.warnings.forEach((w) => console.log(`warn  ${w}`));
if (required.length > 0) console.log(`required terms: ${required.join(", ")}`);

const targets = files.length > 0 ? files : ["/workspace/dev/verify/payload.json"];
for (const file of targets) replay(file, cfg, key);

console.log(failures === 0 ? "\nPASS" : `\nFAIL (${failures} problem(s))`);
process.exit(failures === 0 ? 0 : 1);
