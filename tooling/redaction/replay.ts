/**
 * Replay gate for redact-scope.
 *
 * Runs offline (no provider calls) over captured payloads and asserts that the
 * redacted payload carries none of the scope terms. Also runs a self-test over
 * the matcher's edge cases and the idempotency requirement, because a replay
 * that passes with an empty matcher proves nothing.
 *
 * Usage:
 *   node tooling/redaction/replay.ts [payload.json ...] [--scope <path>] [--quiet]
 *
 * Exit codes: 0 pass, 1 leak or self-test failure, 2 config error.
 */

import { readFileSync } from "node:fs";

import {
    buildSurrogates,
    countBoundedOccurrences,
    ipToSurrogate,
    isSurrogate,
    loadConfig,
    parseScope,
    redactPayload,
    redactText,
    surrogateToIp,
    type Cfg,
} from "../extensions/redact-scope.ts";

const argv = process.argv.slice(2);
const quiet = argv.includes("--quiet");
const scopeFlag = argv.indexOf("--scope");
const scopePath = scopeFlag >= 0 ? argv[scopeFlag + 1] : undefined;

// --require <term> (repeatable): the caller asserts this term MUST be gone from
// the rewritten payload. Without it the leak check can only look for terms the
// scope file lists, so removing a term from the scope would silently weaken the
// gate instead of failing it.
const required: string[] = [];
argv.forEach((arg, i) => {
    if (arg === "--require" && argv[i + 1]) required.push(argv[i + 1]);
});

const files = argv.filter(
    (a, i) =>
        !a.startsWith("--") &&
        !(scopeFlag >= 0 && i === scopeFlag + 1) &&
        !(argv[i - 1] === "--require"),
);

let failures = 0;

function fail(message: string): void {
    failures += 1;
    console.error(`FAIL  ${message}`);
}

function pass(message: string): void {
    if (!quiet) console.log(`ok    ${message}`);
}

// --- self-test -------------------------------------------------------------

function selftest(cfg: Cfg): void {
    console.log("=== self-test ===");

    // Surrogate determinism: same term, same key, same output across loads.
    const again = loadConfig({ mode: "on" });
    const first = cfg.toSurrogate.get([...cfg.toSurrogate.keys()][0] ?? "");
    const second = again?.toSurrogate.get([...cfg.toSurrogate.keys()][0] ?? "");
    if (first && first === second) pass("surrogates are deterministic across config loads");
    else fail("surrogates differ between two loads of the same scope");

    // Category prefixes.
    const badPrefix = cfg.terms.find((t) => {
        const s = cfg.toSurrogate.get(`${t.category}\u0000${t.caseSensitive ? t.term : t.term.toLowerCase()}`);
        return !s?.startsWith(`${t.category}-`);
    });
    if (badPrefix) fail(`surrogate for ${badPrefix.term} lacks the ${badPrefix.category}- prefix`);
    else pass("every surrogate carries its category prefix");

    // Surrogate width is 8 hex unless a collision widened it.
    const widths = [...cfg.toSurrogate.values()].map((s) => s.split("-")[1].length);
    const minWidth = Math.min(...widths);
    if (minWidth >= 8) pass(`surrogate width ${cfg.surrogateWidth} hex (>= 8)`);
    else fail(`surrogate width ${minWidth} hex is below 8`);

    // IPv4 arithmetic round-trips across all four private ranges.
    const ips = ["10.20.0.10", "172.28.1.20", "192.168.100.183", "100.100.5.7"];
    for (const ip of ips) {
        const surrogate = ipToSurrogate(ip);
        const back = surrogate ? surrogateToIp(surrogate) : null;
        if (back === ip) pass(`ip round-trip ${ip} -> ${surrogate} -> ${back}`);
        else fail(`ip round-trip broken for ${ip} (surrogate ${surrogate}, back ${back})`);
    }

    // Non-private addresses are left alone.
    for (const ip of ["8.8.8.8", "127.0.0.1", "0.0.0.0", "203.0.113.9"]) {
        if (ipToSurrogate(ip) === null) pass(`public/loopback untouched: ${ip}`);
        else fail(`${ip} was treated as private`);
    }

    // Boundaries: a project term matches inside paths, not inside longer words.
    // Run against a synthetic scope so the self-test does not depend on the
    // operator's scope file (an empty or partial scope must not mask a
    // matcher bug behind a "term missing" failure).
    const syntheticTerms = parseScope(
        ["proj | playground", "host | x402.local", "org | Acme Test Corp | case_sensitive"].join("\n"),
        "selftest-scope",
    );
    const syntheticWarnings: string[] = [];
    const synthetic = buildSurrogates(Buffer.alloc(32, 9), syntheticTerms, syntheticWarnings);
    const syntheticCfg: Cfg = {
        mode: "on",
        scopePath: "selftest-scope",
        terms: syntheticTerms,
        toSurrogate: synthetic.toSurrogate,
        fromSurrogate: synthetic.fromSurrogate,
        surrogateWidth: synthetic.width,
        warnings: [],
    };

    const probeText = "path /lab/playground/tooling and playgrounds and PLAYGROUND";
    const probe = redactText(probeText, syntheticCfg, "selftest");
    const playgroundTerm = syntheticTerms.find((t) => t.term.toLowerCase() === "playground")!;
    {
        const pathHit = probe.hits.find((h) => h.real === "playground");
        if (pathHit) pass("`playground` matched inside a path segment");
        else fail("`playground` did not match inside /lab/playground/");
        if (probe.out.includes("playgrounds")) pass("`playgrounds` left alone (word boundary)");
        else fail("`playgrounds` was matched");
        const upper = probe.hits.find((h) => h.real === "PLAYGROUND");
        if (playgroundTerm.caseSensitive ? !upper : Boolean(upper)) {
            pass(`case sensitivity honoured (case_sensitive=${playgroundTerm.caseSensitive})`);
        } else {
            fail(`case sensitivity wrong for ${playgroundTerm.term}`);
        }

        // FQDN labels are boundaries: a host term matches a subdomain.
        const fqdn = redactText("connect to seller.x402.local now", syntheticCfg, "selftest");
        if (fqdn.out.includes("seller.host-")) pass("host term matched a subdomain label boundary");
        else fail(`host term did not match inside seller.x402.local: ${fqdn.out}`);
    }

    // Idempotency: redacting twice must not wrap surrogates again.
    const once = redactText(probeText, syntheticCfg, "selftest");
    const twice = redactText(once.out, syntheticCfg, "selftest");
    if (twice.out === once.out && twice.hits.length === 0) pass("redaction is idempotent");
    else fail(`redaction is not idempotent (${twice.hits.length} extra hits)`);

    // Every produced surrogate is recognisable as a surrogate.
    const notRecognised = once.hits.filter((h) => !isSurrogate(h.surrogate));
    if (notRecognised.length === 0) pass("surrogates are self-identifying");
    else fail(`${notRecognised.length} surrogates are not recognisable`);

    // A per-category collision must widen, not silently collapse.
    const colliding = parseScope(
        ["proj | alpha", "proj | beta", "org | alpha"].join("\n"),
        "collision-probe",
    );
    const warnings: string[] = [];
    const built = buildSurrogates(Buffer.alloc(32, 7), colliding, warnings);
    const values = [...built.toSurrogate.values()];
    if (new Set(values).size === values.length) pass("distinct terms get distinct surrogates");
    else fail("surrogate collision survived widening");
}

// --- replay ----------------------------------------------------------------

function replay(file: string, cfg: Cfg): void {
    let payload: unknown;
    try {
        payload = JSON.parse(readFileSync(file, "utf8"));
    } catch (error) {
        console.error(`FAIL  ${file}: not valid JSON (${(error as Error).message})`);
        failures += 1;
        return;
    }

    console.log(`\n=== replay: ${file} ===`);

    const before = JSON.stringify(payload);
    const { payload: redacted, hits, warnings } = redactPayload(payload, cfg);
    const after = JSON.stringify(redacted);

    // JSON validity of the rewritten payload.
    try {
        JSON.parse(after);
        pass("rewritten payload is valid JSON");
    } catch (error) {
        fail(`rewritten payload is not valid JSON: ${(error as Error).message}`);
    }

    // Idempotency on the real payload.
    const twice = redactPayload(redacted, cfg);
    if (twice.hits.length === 0) pass("second pass finds nothing to redact (idempotent)");
    else fail(`second pass redacted ${twice.hits.length} more item(s)`);

    // Per-term leak check with the matcher's own boundary rules.
    console.log(`  terms: ${cfg.terms.length}, redactions: ${hits.length}, ` +
        `bytes ${before.length} -> ${after.length} (+${after.length - before.length})`);
    let leaks = 0;
    for (const term of cfg.terms) {
        const count = countBoundedOccurrences(after, term.term, term.caseSensitive);
        const was = countBoundedOccurrences(before, term.term, term.caseSensitive);
        if (count > 0) {
            leaks += count;
            fail(`${term.category} term ${JSON.stringify(term.term)}: ${was} before, ${count} AFTER`);
        } else if (was > 0) {
            pass(`${term.category} ${JSON.stringify(term.term)}: ${was} -> 0`);
        }
    }
    if (leaks === 0) pass("zero scope-term leaks in the rewritten payload");

    // Caller-asserted requirements: a term that was present must be gone, even
    // if the scope file no longer lists it.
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
    const ipLeaks = after.match(/\b(?:\d{1,3}\.){3}\d{1,3}\b/g)?.filter((ip) => ipToSurrogate(ip)) ?? [];
    if (ipLeaks.length === 0) pass("no private IP literals survived");
    else fail(`private IPs survived: ${[...new Set(ipLeaks)].join(", ")}`);

    warnings.forEach((w) => console.log(`warn  ${w}`));

    // Sample diff: first changed location only, truncated for the report.
    const sample = hits[0];
    if (sample) {
        console.log(`  sample: ${sample.where} [${sample.kind}] ${sample.real} -> ${sample.surrogate}`);
        const idx = before.indexOf(sample.real);
        if (idx >= 0) {
            const ctxBefore = before.slice(Math.max(0, idx - 60), idx + sample.real.length + 60);
            const idxAfter = after.indexOf(sample.surrogate);
            const ctxAfter = after.slice(Math.max(0, idxAfter - 60), idxAfter + sample.surrogate.length + 60);
            console.log(`    before: ...${ctxBefore}...`);
            console.log(`    after : ...${ctxAfter}...`);
        }
    }
}

// --- main -----------------------------------------------------------------

const cfg = loadConfig({ mode: "on", ...(scopePath ? { scopePath } : {}) });
if (!cfg) {
    console.error("redact-scope: scope file missing (set PI_REDACT_SCOPE or pass --scope)");
    process.exit(2);
}

console.log(
    `scope: ${cfg.scopePath} (${cfg.terms.length} terms, surrogate width ${cfg.surrogateWidth})`,
);
if (required.length > 0) console.log(`required terms: ${required.join(", ")}`);
cfg.warnings.forEach((w) => console.log(`warn  ${w}`));

selftest(cfg);

const targets = files.length > 0 ? files : ["/workspace/dev/verify/payload.json"];
for (const file of targets) replay(file, cfg);

console.log(failures === 0 ? "\nPASS" : `\nFAIL (${failures} problem(s))`);
process.exit(failures === 0 ? 0 : 1);
