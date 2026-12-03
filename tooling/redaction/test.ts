/**
 * Unit tests for redact-scope.
 *
 * Split out of replay.ts when Phase 1.5 added regex support: the matcher now has
 * enough edge cases that "self-test" deserved its own entry point. Run with
 *   node tooling/redaction/test.ts
 * Exit code 0 only when every check passes.
 */

import { createHmac } from "node:crypto";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import {
    buildSurrogates,
    ipToSurrogate,
    isSurrogate,
    loadConfig,
    newCtx,
    parseEntries,
    persistMatches,
    redactText,
    surrogateToIp,
    type Cfg,
} from "../extensions/redact-scope.ts";

let checks = 0;
let failures = 0;

function check(name: string, ok: boolean, detail = ""): void {
    checks += 1;
    if (ok) {
        console.log(`ok    ${name}`);
    } else {
        failures += 1;
        console.error(`FAIL  ${name}${detail ? ` — ${detail}` : ""}`);
    }
}

function throws(name: string, fn: () => void): void {
    try {
        fn();
        check(name, false, "no error thrown");
    } catch {
        check(name, true);
    }
}

const KEY = Buffer.alloc(32, 5);

function makeCfg(
    scopeText: string,
    opts: { allowText?: string; matchesPath?: string; regexBudgetMs?: number; key?: Buffer } = {},
): Cfg {
    const key = opts.key ?? KEY;
    const terms = parseEntries(scopeText, "test-scope");
    const allow = parseEntries(opts.allowText ?? "", "test-allow");
    const warnings: string[] = [];
    const { toSurrogate, fromSurrogate, width } = buildSurrogates(key, terms, warnings);
    return {
        mode: "on",
        scopePath: "test-scope",
        allowPath: "test-allow",
        matchesPath: opts.matchesPath ?? join(tmpdir(), "redact-scope-none.jsonl"),
        terms,
        allow,
        toSurrogate,
        fromSurrogate,
        persisted: new Set(),
        surrogateWidth: width,
        regexCount: terms.filter((t) => t.kind === "regex").length,
        regexBudgetMs: opts.regexBudgetMs ?? 50,
        warnings,
    };
}

// ===========================================================================
// Phase 1 checks (17)
// ===========================================================================

const baseCfg = makeCfg(
    [
        "proj | playground",
        "host | x402.local",
        "org | Acme Test Corp | case_sensitive",
    ].join("\n"),
);

{
    const again = makeCfg(
        ["proj | playground", "host | x402.local", "org | Acme Test Corp | case_sensitive"].join("\n"),
    );
    const key = `proj\u0000playground`;
    check(
        "surrogates are deterministic across config loads",
        baseCfg.toSurrogate.get(key) === again.toSurrogate.get(key),
    );
}

check(
    "every surrogate carries its category prefix",
    [...baseCfg.toSurrogate.entries()].every(([canonical, surrogate]) =>
        surrogate.startsWith(`${canonical.split("\u0000")[0]}-`),
    ),
);

check("surrogate width is 8 hex", baseCfg.surrogateWidth === 8);

for (const ip of ["10.20.0.10", "172.28.1.20", "192.168.100.183", "100.100.5.7"]) {
    const surrogate = ipToSurrogate(ip);
    check(
        `ip round-trip ${ip} -> ${surrogate}`,
        Boolean(surrogate) && surrogateToIp(surrogate!) === ip,
    );
}

for (const ip of ["8.8.8.8", "127.0.0.1", "0.0.0.0", "203.0.113.9"]) {
    check(`public/loopback untouched: ${ip}`, ipToSurrogate(ip) === null);
}

const pathProbe = redactText("path /lab/playground/tooling and playgrounds", baseCfg, "t");
check("`playground` matched inside a path segment", pathProbe.hits.some((h) => h.real === "playground"));
check("`playgrounds` left alone (word boundary)", pathProbe.out.includes("playgrounds"));

const caseProbe = redactText("PLAYGROUND", baseCfg, "t");
check("case-insensitive by default", caseProbe.hits.length === 1);

const caseSensitiveCfg = makeCfg("org | Acme Test Corp | case_sensitive");
check(
    "case_sensitive literal is not matched case-insensitively",
    redactText("acme test corp", caseSensitiveCfg, "t").hits.length === 0,
);

const once = redactText("path /lab/playground/tooling", baseCfg, "t");
const twice = redactText(once.out, baseCfg, "t");
check("redaction is idempotent", twice.out === once.out && twice.hits.length === 0);

check("surrogates are self-identifying", once.hits.every((h) => isSurrogate(h.surrogate)));

{
    const entries = parseEntries(["proj | alpha", "proj | beta", "org | alpha"].join("\n"), "c");
    const warnings: string[] = [];
    const built = buildSurrogates(Buffer.alloc(32, 7), entries, warnings);
    const values = [...built.toSurrogate.values()];
    check("distinct terms get distinct surrogates", new Set(values).size === values.length);
}

{
    const fqdnCfg = makeCfg("host | x402.local");
    const out = redactText("connect to seller.x402.local now", fqdnCfg, "t");
    check("host term matched across a subdomain label boundary", out.hits.length === 1);
}

check(
    "regex-free scope reports zero regex entries",
    baseCfg.regexCount === 0 && baseCfg.terms.every((t) => t.kind === "literal"),
);

// ===========================================================================
// Phase 1.5 checks (8)
// ===========================================================================

// 1. Regex surrogate hashes the MATCHED SUBSTRING, not the pattern.
{
    const cfg = makeCfg("proj | /playground-[a-z0-9-]+/");
    const text = "playground-prod then playground-dev then playground-prod";
    const { hits } = redactText(text, cfg, "t", newCtx(cfg), KEY);

    const prod = hits.filter((h) => h.real === "playground-prod").map((h) => h.surrogate);
    const dev = hits.filter((h) => h.real === "playground-dev").map((h) => h.surrogate);
    const expected = `proj-${createHmac("sha256", KEY).update("playground-prod").digest("hex").slice(0, 8)}`;

    check("two distinct matches get two distinct surrogates", new Set([prod[0], dev[0]]).size === 2);
    check("same substring gets the same surrogate", prod.length === 2 && prod[0] === prod[1]);
    check("surrogate is HMAC of the matched substring", prod[0] === expected, `${prod[0]} vs ${expected}`);
}

// 2. Literal + regex matching the same text -> one surrogate, the literal's.
{
    const cfg = makeCfg(["proj | playground", "proj | /playground/"].join("\n"));
    const { hits } = redactText("playground", cfg, "t", newCtx(cfg), KEY);
    const literalSurrogate = cfg.toSurrogate.get("proj\u0000playground");
    check("literal + regex on the same text yields one hit", hits.length === 1, `${hits.length} hits`);
    check("the literal wins the tie", hits[0]?.surrogate === literalSurrogate, JSON.stringify(hits[0]));
}

// 3. Over-long pattern rejected at load.
throws("over-long regex (>200 chars) rejected", () =>
    parseEntries(`proj | /${"a".repeat(201)}/`, "t"),
);

// 4. Nested quantifier rejected at load.
throws("nested quantifier regex rejected", () => parseEntries("proj | /(\\w+)+/", "t"));

// 5. Bare wildcard rejected at load.
throws("bare \\w+ rejected", () => parseEntries("proj | /\\w+/", "t"));
throws("bare .* rejected", () => parseEntries("proj | /.*/", "t"));

// 6. Regex budget: trips, literals still redact.
{
    const cfg = makeCfg(["proj | /node-[a-z0-9]{2,}/", "proj | playground"].join("\n"), {
        regexBudgetMs: 0,
    });
    const text = `${"node-ab ".repeat(1000)}playground`;
    const ctx = newCtx(cfg);
    const { out, hits } = redactText(text, cfg, "t", ctx, KEY);
    check("budget trips with a zero-ms budget", ctx.budgetExceeded);
    check("literals still redact when the regex budget is gone", out.includes("proj-") && hits.some((h) => h.via === "literal"));
    check("no regex match was redacted after the budget tripped", !hits.some((h) => h.via === "regex"));

    // Observation, not an assertion: 1000 matches inside a real 50 ms budget.
    const warm = makeCfg("proj | /node-[a-z0-9]{2,}/", { regexBudgetMs: 50 });
    const warmCtx = newCtx(warm);
    const started = Date.now();
    redactText("node-ab ".repeat(1000), warm, "t", warmCtx, KEY);
    console.log(
        `info  1000 regex matches took ${Date.now() - started} ms with a 50 ms budget ` +
            `(tripped: ${warmCtx.budgetExceeded})`,
    );
}

// 7. matches.jsonl round-trip: write, reload, restore returns the original.
{
    const dir = mkdtempSync(join(tmpdir(), "redact-scope-"));
    const scopePath = join(dir, "scope.txt");
    const matchesPath = join(dir, "matches.jsonl");
    writeFileSync(scopePath, "proj | /playground-[a-z0-9-]+/\nhost | x402.local\n");

    process.env.PI_REDACT_SCOPE = scopePath;
    process.env.PI_REDACT_MATCHES = matchesPath;
    process.env.PI_REDACT_ALLOW = join(dir, "allow.txt");

    const cfg = loadConfig({ mode: "on", scopePath, matchesPath })!;
    const ctx = newCtx(cfg);
    const { out, hits } = redactText("deploy playground-prod on seller.x402.local", cfg, "t", ctx, KEY);
    persistMatches(cfg, ctx);

    const reloaded = loadConfig({ mode: "on", scopePath, matchesPath })!;
    const regexHit = hits.find((h) => h.via === "regex")!;
    check(
        "matches.jsonl persists the regex surrogate",
        reloaded.fromSurrogate.get(regexHit.surrogate) === regexHit.real,
        `${regexHit.surrogate} -> ${reloaded.fromSurrogate.get(regexHit.surrogate)}`,
    );
    check("persisted map restores the original text", out.includes(regexHit.surrogate));
    check(
        "literal surrogates stay recomputable without the file",
        reloaded.toSurrogate.get("host\u0000x402.local") === cfg.toSurrogate.get("host\u0000x402.local"),
    );
    delete process.env.PI_REDACT_SCOPE;
    delete process.env.PI_REDACT_MATCHES;
    delete process.env.PI_REDACT_ALLOW;
}

// 8. Allowlist wins over a scope match.
{
    // `(?![a-z0-9-])` instead of `$`: `$` only anchors at end-of-string unless
    // the `m` flag is set, and even with `m` it anchors at line ends, so a
    // hostname in the middle of a sentence is missed. See the report.
    const cfg = makeCfg("host | /[a-z0-9][a-z0-9-]*\\.(internal|corp|lan|local)(?![a-z0-9-])/", {
        allowText: "host | host.containers.internal",
    });
    const { out, hits } = redactText(
        "connect host.containers.internal and db01.corp now",
        cfg,
        "t",
        newCtx(cfg),
        KEY,
    );
    check("allowlisted pattern is not redacted", out.includes("host.containers.internal"));
    check("non-allowlisted match is still redacted mid-line", hits.some((h) => h.real === "db01.corp"));

    // An allow span protects a *sub-span* match too: the host regex matches
    // `docker.internal` inside the allowlisted `host.docker.internal`.
    const nested = redactText("Leave host.containers.internal alone", cfg, "t", newCtx(cfg), KEY);
    check(
        "allow span protects a sub-span regex match",
        nested.hits.length === 0 && nested.out.includes("host.containers.internal"),
        JSON.stringify(nested.hits),
    );

    // Documents why we do not ship the `$`-anchored example from the brief.
    const dollarCfg = makeCfg("host | /[a-z0-9-]+\\.(internal|corp)$/ im");
    const dollar = redactText("connect host.containers.internal and db01.corp now", dollarCfg, "t", newCtx(dollarCfg), KEY);
    check("`$`-anchored pattern misses a mid-line hostname (expected)", dollar.hits.length === 0);
}

// ===========================================================================

console.log(`\n${checks} checks, ${failures} failure(s)`);
process.exit(failures === 0 ? 0 : 1);
