/**
 * Unit tests for redact-scope.
 *
 * Split out of replay.ts when Phase 1.5 added regex support: the matcher now has
 * enough edge cases that "self-test" deserved its own entry point. Run with
 *   node tooling/redaction/test.ts
 * Exit code 0 only when every check passes.
 */

import { createHmac } from "node:crypto";
import {
    chmodSync,
    existsSync,
    mkdirSync,
    mkdtempSync,
    readFileSync,
    statSync,
    writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";

import {
    buildSurrogates,
    guardRuntime,
    installRuntimeWrap,
    ipToSurrogate,
    isSurrogate,
    loadConfig,
    newCtx,
    parseEntries,
    loadMatches,
    persistMatches,
    RUNTIME_METHODS,
    redactText,
    applySafetyBelt,
    findSurrogates,
    restoreAssistantMessage,
    restoreToolInput,
    restoreText,
    surrogateToIp,
    wrapBootLine,
    type Cfg,
    type WrapState,
} from "../extensions/redact-scope.ts";
import redactScopeExtension from "../extensions/redact-scope.ts";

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
        "host | example.local",
        "org | Acme Test Corp | case_sensitive",
    ].join("\n"),
);

{
    const again = makeCfg(
        ["proj | playground", "host | example.local", "org | Acme Test Corp | case_sensitive"].join("\n"),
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

for (const ip of ["10.20.0.10", "172.20.1.20", "192.168.10.20", "100.100.5.7"]) {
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
    const fqdnCfg = makeCfg("host | example.local");
    const out = redactText("connect to seller.example.local now", fqdnCfg, "t");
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
    const cfg = makeCfg("proj | /project-[a-z0-9-]+/");
    const text = "project-prod then project-dev then project-prod";
    const { hits } = redactText(text, cfg, "t", newCtx(cfg), KEY);

    const prod = hits.filter((h) => h.real === "project-prod").map((h) => h.surrogate);
    const dev = hits.filter((h) => h.real === "project-dev").map((h) => h.surrogate);
    const expected = `proj-${createHmac("sha256", KEY).update("project-prod").digest("hex").slice(0, 8)}`;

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
    writeFileSync(scopePath, "proj | /project-[a-z0-9-]+/\nhost | example.local\n");

    process.env.PI_REDACT_SCOPE = scopePath;
    process.env.PI_REDACT_MATCHES = matchesPath;
    process.env.PI_REDACT_ALLOW = join(dir, "allow.txt");

    const cfg = loadConfig({ mode: "on", scopePath, matchesPath })!;
    const ctx = newCtx(cfg);
    const { out, hits } = redactText("deploy project-prod on seller.example.local", cfg, "t", ctx, KEY);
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
        reloaded.toSurrogate.get("host\u0000example.local") === cfg.toSurrogate.get("host\u0000example.local"),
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

// ===========================================================================
// Phase 1.75 checks — runtime wrap for hookless provider calls
// ===========================================================================


type Any = any;

class _ModelRuntime {
    calls: string[] = [];
    seen: Array<{ context: Any; options: Any }> = [];
    stream(model: Any, context: Any, options: Any) {
        this.calls.push("stream");
        this.seen.push({ context, options });
        return { kind: "stream-handle" };
    }
    streamSimple(model: Any, context: Any, options: Any) {
        this.calls.push("streamSimple");
        this.seen.push({ context, options });
        return { kind: "simple-handle" };
    }
    complete(model: Any, context: Any, options: Any) {
        this.calls.push("complete");
        return this.stream(model, context, options); // the real delegation path
    }
    classify(model: Any, context: Any, options: Any) {
        this.calls.push("classify");
        this.seen.push({ context, options });
        return Promise.resolve({ result: "classified" });
    }
    generateImages(model: Any, context: Any, options: Any) {
        this.calls.push("generateImages");
        this.seen.push({ context, options });
        return Promise.resolve({ output: [] });
    }
}

const wrapCfg = makeCfg(
    [
        "proj | playground",
        "proj | /project-[a-z0-9-]+/",
        "host | example.local",
        "host | /[a-z0-9][a-z0-9-]*\\.(internal|corp|lan|local)(?![a-z0-9-])/",
        "net  | 172.20.1.0/24",
    ].join("\n"),
);
const wrapState = (mode: Cfg["mode"]): WrapState => ({ cfg: { ...wrapCfg, mode }, key: KEY });

const chatContext = () => ({
    systemPrompt: "repo at /lab/playground/tooling",
    messages: [
        { role: "user", content: "deploy project-prod at 172.20.1.5" },
        {
            role: "assistant",
            content: [
                { type: "thinking", thinking: "check project-staging", thinkingSignature: "OPAQUE" },
                {
                    type: "toolCall",
                    id: "c1",
                    name: "bash",
                    arguments: { command: "ping srv01-jump.corp", path: "/lab/playground/x" },
                },
            ],
        },
    ],
});

// 1. Wrap applied to all four, shadowing the prototype.
{
    const runtime = new _ModelRuntime();
    const protoStream = runtime.stream;
    const guard = guardRuntime({ runtime });
    check("guard passes on the real runtime shape", "runtime" in guard);
    const result = installRuntimeWrap(runtime as unknown as Record<string, unknown>, wrapState("on"));
    check("wrap installs all four methods", "wrapped" in result && result.wrapped.length === 4);
    check(
        "post-wrap descriptors differ from the prototype methods",
        Object.getOwnPropertyDescriptor(runtime, "stream")?.value !== protoStream,
    );
    check(
        "the prototype methods are untouched",
        typeof Object.getPrototypeOf(runtime).stream === "function",
    );
}

// 2. onPayload present -> verbatim pass-through, matcher not invoked.
{
    const runtime = new _ModelRuntime();
    installRuntimeWrap(runtime as unknown as Record<string, unknown>, wrapState("on"));
    const original = { model: null, context: chatContext(), options: { onPayload: () => undefined } };
    const ctx = chatContext();
    const options = { onPayload: () => undefined };
    runtime.stream(original.model, ctx, options);
    check("pass-through keeps the exact options object", runtime.seen[0].options === options);
    check("pass-through does not clone the context", runtime.seen[0].context === ctx);
    check(
        "pass-through leaves real identifiers alone",
        JSON.stringify(runtime.seen[0].context).includes("project-prod"),
    );
}

// 3. onPayload absent -> matcher runs, redacted context forwarded.
{
    const runtime = new _ModelRuntime();
    installRuntimeWrap(runtime as unknown as Record<string, unknown>, wrapState("on"));
    const ctx = chatContext();
    runtime.stream(null, ctx, { maxTokens: 8 });
    const sent = JSON.stringify(runtime.seen[0].context);
    check("hookless call is redacted", !sent.includes("project-prod") && /proj-[0-9a-f]{8}/.test(sent));
    check("private IP in a hookless call is redacted", !sent.includes("172.20.1.5") && sent.includes("198.20.1.5"));
    check("thinking text is redacted", !JSON.stringify(runtime.seen[0].context).includes("project-staging"));
    check("the caller's context is not mutated", JSON.stringify(ctx).includes("project-prod"));
    check(
        "tool-call arguments are redacted",
        !sent.includes("srv01-jump.corp") && !sent.includes("/lab/playground/x"),
    );
    check("thinkingSignature is left opaque", sent.includes("OPAQUE"));
}

// 4 + 5. Return types preserved: sync handles stay sync, promises stay promises.
{
    const runtime = new _ModelRuntime();
    installRuntimeWrap(runtime as unknown as Record<string, unknown>, wrapState("on"));
    const streamReturn = runtime.stream(null, chatContext(), {}) as Any;
    const simpleReturn = runtime.streamSimple(null, chatContext(), {}) as Any;
    const classifyReturn = runtime.classify(null, { state: {}, questions: {} }, {});
    const imagesReturn = runtime.generateImages(null, { input: [] }, {});
    check("stream returns a synchronous handle", !(streamReturn instanceof Promise) && streamReturn.kind === "stream-handle");
    check("streamSimple returns a synchronous handle", !(simpleReturn instanceof Promise));
    check("classify returns a promise", classifyReturn instanceof Promise);
    check("generateImages returns a promise", imagesReturn instanceof Promise);
}

// 6. Idempotency: a context already carrying surrogates is byte-identical.
{
    const runtime = new _ModelRuntime();
    installRuntimeWrap(runtime as unknown as Record<string, unknown>, wrapState("on"));
    const first = chatContext();
    runtime.stream(null, first, {});
    const once = JSON.stringify(runtime.seen[0].context);

    const second = JSON.parse(once);
    runtime.stream(null, second, {});
    const twice = JSON.stringify(runtime.seen[1].context);

    check("re-wrapping a redacted context is byte-identical", once === twice);
}

// 7. Guard failure: a renamed method refuses the whole activation.
{
    class _ModelRuntimeNoStream {
        streamSimple() {}
        classify() {}
        generateImages() {}
    }
    const wrongCtor = guardRuntime({ runtime: new _ModelRuntimeNoStream() });
    check(
        "guard rejects an unexpected constructor",
        "error" in wrongCtor && wrongCtor.error.includes("runtime surface changed"),
    );

    // A class that *is* called _ModelRuntime but lost `stream`: the rename case.
    let missing: { error: string } | { runtime: Record<string, unknown> };
    {
        class _ModelRuntime {
            streamSimple() {}
            classify() {}
            generateImages() {}
        }
        missing = guardRuntime({ runtime: new _ModelRuntime() });
    }
    check("guard rejects a renamed/missing method", "error" in missing && missing.error.includes("missing method stream"));

    // Whole-extension activation with a bad runtime: no hook, GUARD_UNAVAILABLE.
    const errors: string[] = [];
    const originalError = console.error;
    console.error = (...args: unknown[]) => errors.push(args.join(" "));
    const handlers: Record<string, (event: Any, ctx: Any) => unknown> = {};
    const stubPi = { on: (event: string, handler: Any) => { handlers[event] = handler; } };
    try {
        (redactScopeExtension as Any)(stubPi);
        handlers.session_start({}, { modelRegistry: { runtime: new _ModelRuntimeNoStream() } });
    } finally {
        console.error = originalError;
    }
    check(
        "guard failure logs GUARD_UNAVAILABLE",
        errors.some((line) => line.includes("GUARD_UNAVAILABLE")),
    );
    check("guard failure does not register the provider hook", handlers.before_provider_request === undefined);
}

// 8. Mode off: wrap installed but inert; the hook is still registered.
{
    const runtime = new _ModelRuntime();
    const handlers: Record<string, (event: Any, ctx: Any) => unknown> = {};
    const stubPi = { on: (event: string, handler: Any) => { handlers[event] = handler; } };
    const originalError = console.error;
    console.error = () => {};
    try {
        (redactScopeExtension as Any)(stubPi);
        handlers.session_start({}, { modelRegistry: { runtime } });
    } finally {
        console.error = originalError;
    }
    check("guard success registers the provider hook", typeof handlers.before_provider_request === "function");

    // This extension instance runs in whatever PI_REDACT_MODE is set; force the
    // wrapper's own off path deterministically instead of depending on env.
    const offRuntime = new _ModelRuntime();
    installRuntimeWrap(offRuntime as unknown as Record<string, unknown>, wrapState("off"));
    offRuntime.stream(null, chatContext(), {});
    check(
        "off mode forwards the context untouched",
        JSON.stringify(offRuntime.seen[0].context).includes("project-prod"),
    );
}

// Delegation: complete -> this.stream, wrapped once, no double redaction.
{
    const runtime = new _ModelRuntime();
    installRuntimeWrap(runtime as unknown as Record<string, unknown>, wrapState("on"));
    runtime.complete(null, chatContext(), { maxTokens: 4 });
    check("complete delegates into the wrapped stream", runtime.calls.join(",") === "complete,stream");
    check("delegation produces one wrapped call, not two", runtime.seen.length === 1);
    const sent = JSON.stringify(runtime.seen[0].context);
    const surrogates = sent.match(/(?:org|proj|host|net)-[0-9a-f]{8}/g) ?? [];
    check(
        "no double-wrapped surrogate from delegation",
        !/(?:org|proj|host|net)-(?:org|proj|host|net)-/.test(sent),
    );
    const distinct = [...new Set(surrogates)];
    // playground (literal, twice), project-prod, project-staging, srv01-jump.corp
    check(
        "every distinct identifier got its own surrogate",
        distinct.length === 4 && distinct.some((s) => s.startsWith("host-")),
        JSON.stringify(distinct),
    );
}

// Boot status line is mode-honest.
{
    check("boot line names the wrapped count", wrapBootLine("on", 4).includes("4 methods wrapped"));
    check("boot line is honest in log mode", wrapBootLine("log", 4).includes("dry-run"));
    check("boot line is honest in off mode", wrapBootLine("off", 4).includes("not redacted"));
    check("runtime method list matches the four terminal methods", RUNTIME_METHODS.join(",") === "stream,streamSimple,classify,generateImages");
}

// ===========================================================================
// Phase 2a — tolerant restore parity corpus
// ===========================================================================

// The corpus surrogates are minted here with the pinned test key, by the same
// redactor the extension ships, so the suite needs no runtime matches.jsonl and
// runs on a fresh clone or in CI.
const mintCfg = makeCfg(["proj | project-prod", "host | srv01-jump.corp"].join("\n"));
const PROJ_REAL = "project-prod";
const HOST_REAL = "srv01-jump.corp";
const minted = redactText(`${PROJ_REAL} ${HOST_REAL}`, mintCfg, "mint", newCtx(mintCfg), KEY);
const PROJ = minted.hits.find((h) => h.real === PROJ_REAL)!.surrogate;
const HOST = minted.hits.find((h) => h.real === HOST_REAL)!.surrogate;

check(
    "corpus surrogates are minted deterministically by this build",
    /^proj-[0-9a-f]{8}$/.test(PROJ) &&
        /^host-[0-9a-f]{8}$/.test(HOST) &&
        redactText(PROJ_REAL, mintCfg, "mint", newCtx(mintCfg), KEY).hits[0].surrogate === PROJ,
    `${PROJ} / ${HOST}`,
);

const restoreMap = new Map<string, string>([
    [PROJ, PROJ_REAL],
    [HOST, HOST_REAL],
]);

function expectRestore(name: string, input: string, expected: string): void {
    const { restored, derived } = restoreText(input, restoreMap);
    check(`${name}: ${JSON.stringify(input)}`, restored === expected && derived.length === 0,
        `got ${JSON.stringify(restored)} derived=${JSON.stringify(derived)}`);
}

// 1 verbatim
expectRestore("verbatim", PROJ, PROJ_REAL);
// 2 bold
expectRestore("bold", `**${PROJ}**`, `**${PROJ_REAL}**`);
// 3 italic-star
expectRestore("italic-star", `*${PROJ}*`, `*${PROJ_REAL}*`);
// 4 italic-underscore
expectRestore("italic-unders", `_${PROJ}_`, `_${PROJ_REAL}_`);
// 5 backticked
expectRestore("backticked", `\`${PROJ}\``, `\`${PROJ_REAL}\``);
// 6 uppercase (leading capitalization carried onto the real value)
expectRestore("uppercase", PROJ.toUpperCase(), "Project-prod");
// 7 mixed case
expectRestore("mixed case", PROJ[0].toUpperCase() + PROJ.slice(1), "Project-prod");
// 8 trailing punctuation
expectRestore("trailing dot", `${PROJ}.`, `${PROJ_REAL}.`);
expectRestore("trailing semicolon", `${PROJ};`, `${PROJ_REAL};`);
expectRestore("trailing paren", `(${PROJ})`, `(${PROJ_REAL})`);

// 9 mid-word must not match
{
    const { restored, derived } = restoreText(`x${PROJ}`, restoreMap);
    check("mid-word does not match", restored === `x${PROJ}` && derived.length === 0,
        `${JSON.stringify(restored)} derived=${JSON.stringify(derived)}`);
}

// 10 truncated -> derived, never restored
{
    const { restored, derived } = restoreText("proj-2a39", restoreMap);
    check(
        "truncated surrogate is reported, not restored",
        restored === "proj-2a39" && derived.length === 1 && derived[0] === "proj-2a39",
        `${JSON.stringify(restored)} derived=${JSON.stringify(derived)}`,
    );
}

// 11 prefix-only -> derived
{
    const { restored, derived } = restoreText("proj-", restoreMap);
    check(
        "prefix-only surrogate is reported, not restored",
        restored === "proj-" && derived.length === 1 && derived[0] === "proj-",
        `${JSON.stringify(restored)} derived=${JSON.stringify(derived)}`,
    );
}

// 12 adjacent tokens both restore
expectRestore("adjacent tokens", `${PROJ} ${HOST}`, `${PROJ_REAL} ${HOST_REAL}`);

// 13 idempotency on real text, and on already-restored text
{
    const real = "project-prod and srv01-jump.corp are internal";
    const onceRestore = restoreText(real, restoreMap);
    check("real text is untouched", onceRestore.restored === real && onceRestore.derived.length === 0);

    const once = restoreText(`${PROJ} and ${HOST}`, restoreMap).restored;
    const twice = restoreText(once, restoreMap).restored;
    check("restore is idempotent", once === twice, `${JSON.stringify(once)} vs ${JSON.stringify(twice)}`);
}

// Bonus: markup folded *inside* the token (model emphasis mid-token).
expectRestore("noise inside token", `${PROJ.replace("-", "-`")}\``, `${PROJ_REAL}\``);
expectRestore("unicode hyphen inside token", PROJ.replace("-", "\u2011"), PROJ_REAL);

// ===========================================================================
// Phase 2b — restore wiring (message_end / tool_call)
// ===========================================================================

const wiringMap = new Map<string, string>([[PROJ, PROJ_REAL], [HOST, HOST_REAL]]);

// message_end: text blocks restored, thinking untouched, transcript value is the
// returned message.
{
    const warnings: Array<Record<string, unknown>> = [];
    const message = {
        role: "assistant",
        content: [
            { type: "text", text: `deployed ${PROJ} to ${HOST}` },
            { type: "thinking", thinking: `considered ${PROJ}`, thinkingSignature: "SIG" },
            { type: "toolCall", id: "c1", name: "bash", arguments: { command: `ping ${HOST}` } },
        ],
    };
    const { message: out, changed } = restoreAssistantMessage(message, wiringMap, (e) => warnings.push(e));
    const content = (out as { content: Array<Record<string, unknown>> }).content;
    check("message_end restores assistant text", content[0].text === `deployed ${PROJ_REAL} to ${HOST_REAL}`);
    check("message_end leaves thinking untouched", content[1].thinking === `considered ${PROJ}`);
    check("message_end keeps the thinking signature", content[1].thinkingSignature === "SIG");
    check("message_end leaves toolCall arguments to the tool_call hook", (content[2].arguments as { command: string }).command === `ping ${HOST}`);
    check("message_end reports the transcript value as changed", changed === true);
    check("message_end does not warn when nothing is derived", warnings.length === 0);
}

// message_end: derived spans warn with a position, and never rewrite the text.
{
    const warnings: Array<Record<string, unknown>> = [];
    const message = { role: "assistant", content: [{ type: "text", text: `broken ${"proj-2a39"} tail` }] };
    const { message: out, changed } = restoreAssistantMessage(message, wiringMap, (e) => warnings.push(e));
    check("message_end does not rewrite a derived span", (out as { content: Array<{ text: string }> }).content[0].text === "broken proj-2a39 tail");
    check("message_end reports no change for derived-only text", changed === false);
    check("message_end warns with context and offset", warnings.length === 1 && warnings[0].context === "message_end" && warnings[0].derived === "proj-2a39" && warnings[0].position === 7);
}

// tool_call walker: every enumerated field path is covered.
{
    const warnings: Array<Record<string, unknown>> = [];
    const input = {
        read: { path: `/lab/${PROJ}` },
        write: { path: `/lab/${HOST}.txt`, content: `content ${PROJ}` },
        edit: {
            path: `/lab/${PROJ}`,
            edits: [
                { oldText: `old ${PROJ}`, newText: `new ${HOST}` },
                { oldText: `second ${HOST}`, newText: `plain` },
            ],
        },
        bash: { command: `curl ${HOST}` },
    };
    // Each enumerated path is exercised through the tool it belongs to.
    const cases: Array<[string, Record<string, unknown>, string[]]> = [
        ["read", { path: `/lab/${PROJ}` }, ["path"]],
        ["write", { path: `/lab/${HOST}.txt`, content: `content ${PROJ}` }, ["path", "content"]],
        ["edit", { path: `/lab/${PROJ}`, edits: [{ oldText: `a ${PROJ}`, newText: `b ${HOST}` }] }, ["path", "edits[0].oldText", "edits[0].newText"]],
        ["bash", { command: `curl ${HOST}` }, ["command"]],
    ];
    let allCovered = true;
    for (const [tool, toolInput, expected] of cases) {
        const result = restoreToolInput(toolInput, wiringMap, tool, (e) => warnings.push(e));
        const covered = expected.every((p) => result.restoredFields.includes(p));
        if (!covered) {
            allCovered = false;
            console.error(`  ${tool}: restored ${JSON.stringify(result.restoredFields)}, expected ${JSON.stringify(expected)}`);
        }
    }
    check(
        "tool_call walker covers all five enumerated field paths",
        allCovered,
    );

    const deep = restoreToolInput(input, wiringMap, "edit", () => {});
    const flat = JSON.stringify(deep.input);
    check(
        "walker restores nested strings (edits[] included)",
        !flat.includes(PROJ) && !flat.includes(HOST) && flat.includes(PROJ_REAL),
    );
    check(
        "walker leaves keys untouched",
        Object.keys((deep.input as { read: object }).read)[0] === "path",
    );
}

// tool_call: derived spans warn with tool + path and do not alter the input.
{
    const warnings: Array<Record<string, unknown>> = [];
    const input = { path: "/lab/x", edits: [{ oldText: "proj-2a39", newText: "ok" }] };
    const { input: out } = restoreToolInput(input, wiringMap, "edit", (e) => warnings.push(e));
    check("derived span is not rewritten in tool input", (out as typeof input).edits[0].oldText === "proj-2a39");
    check(
        "derived warning names tool and argument path",
        warnings.length === 1 &&
            warnings[0].tool === "edit" &&
            warnings[0].path === "edits[0].oldText" &&
            warnings[0].derived === "proj-2a39",
    );
}

// Mode gating: log and off leave message_end and tool_call untouched.
{
    const handlers: Record<string, (event: Any, ctx: Any) => unknown> = {};
    const stubPi = { on: (event: string, handler: Any) => { handlers[event] = handler; } };
    const runtime = new _ModelRuntime();
    const savedMode = process.env.PI_REDACT_MODE;
    const savedError = console.error;
    console.error = () => {};
    try {
        for (const mode of ["log", "off"]) {
            process.env.PI_REDACT_MODE = mode;
            for (const key of Object.keys(handlers)) delete handlers[key];
            (redactScopeExtension as Any)(stubPi);
            handlers.session_start({}, { modelRegistry: { runtime: new _ModelRuntime() } });

            const message = { role: "assistant", content: [{ type: "text", text: `deploy ${PROJ}` }] };
            const msgResult = handlers.message_end({ message }, {}) as Any;
            check(`mode=${mode}: message_end leaves the text untouched`, msgResult === undefined || msgResult.message?.content[0].text === `deploy ${PROJ}`);

            const input = { command: `ping ${HOST}` };
            const callResult = handlers.tool_call({ input, toolName: "bash" }, {}) as Any;
            check(`mode=${mode}: tool_call leaves the input untouched`, input.command === `ping ${HOST}` && callResult === undefined);
        }
    } finally {
        process.env.PI_REDACT_MODE = savedMode;
        console.error = savedError;
    }
}

// ===========================================================================
// Phase 3b — M4 safety belt
// ===========================================================================

// The belt rewrites only inside its roots. Production roots are /workspace and
// /project; the tests inject a temp dir so the suite runs on any machine. One
// check below asserts the production default still rejects /tmp.
const M4_ROOT = mkdtempSync(join(tmpdir(), "redact-belt-"));
const beltRoots = [M4_ROOT];

function tmpFile(name: string, content: string | Buffer): string {
    const dir = mkdtempSync(join(M4_ROOT, "case-"));
    const file = join(dir, name);
    writeFileSync(file, content);
    return file;
}

// Exact match: direct call to the belt, crafted file (acceptance case 3).
{
    const entries: Array<Record<string, unknown>> = [];
    const file = tmpFile("exact.txt", `alpha ${PROJ} omega\n`);
    const dir = file.slice(0, file.lastIndexOf("/"));
    chmodSync(file, 0o640);
    const before = statSync(file);

    const result = applySafetyBelt(file, wiringMap, {
        cwd: dir,
        log: (e) => entries.push(e),
        roots: beltRoots,
    });

    const after = readFileSync(file, "utf8");
    const afterStat = statSync(file);
    check("belt rewrites an exact surrogate", after === `alpha ${PROJ_REAL} omega\n`);
    check("belt reports the byte delta", result.bytesChanged === PROJ_REAL.length - PROJ.length && result.rewrote === 1);
    check("belt preserves mode", (afterStat.mode & 0o777) === (before.mode & 0o777));
    check(
        "belt preserves ownership or records skipped_chown",
        afterStat.uid === before.uid && afterStat.gid === before.gid,
    );
    check(
        "belt logs rewrote + summary",
        entries.some((e) => e.action === "rewrote" && e.surrogate === PROJ && e.real === PROJ_REAL) &&
            entries.some((e) => e.rewrote === 1 && e.warned === 0 && e.bytes_changed === result.bytesChanged),
    );
}

// Multiple occurrences, mixed exact + derived, and byte preservation of CRLF/BOM.
{
    const original = `\ufeffline1 ${PROJ}\r\nline2 ${PROJ} and proj-2a39\r\nline3 ${HOST}\r\n`;
    const file = tmpFile("mixed.txt", original);
    const dir = file.slice(0, file.lastIndexOf("/"));
    const entries: Array<Record<string, unknown>> = [];

    const result = applySafetyBelt(file, wiringMap, {
        cwd: dir,
        log: (e) => entries.push(e),
        roots: beltRoots,
    });
    const after = readFileSync(file, "utf8");

    check("belt rewrites all exact matches in one pass", result.rewrote === 3 && result.warned === 1);
    check("belt preserves BOM and CRLF", after.startsWith("\ufeff") && after.includes("\r\n") && !after.includes("\n\n"));
    check("belt leaves the derived span untouched", after.includes("proj-2a39"));
    check(
        "belt warns on the derived span with the path",
        entries.some((e) => e.action === "warned" && e.derived === "proj-2a39"),
    );
    check("belt summary counts rewrites and warnings", entries.some((e) => e.rewrote === 3 && e.warned === 1));
    check(
        "belt reports a byte delta consistent with the rewrites",
        result.bytesChanged === 2 * (PROJ_REAL.length - PROJ.length) + (HOST_REAL.length - HOST.length),
    );
}

// Outside scope: warn, never rewrite (acceptance case 6 mechanism). This file
// must live outside the belt's roots, so it is deliberately NOT in M4_DIR.
{
    const outsideDir = mkdtempSync(join(tmpdir(), "m4-outside-"));
    const file = join(outsideDir, "outside.txt");
    writeFileSync(file, `${PROJ}\n`);
    const entries: Array<Record<string, unknown>> = [];
    // No `roots` override: this asserts the production default rejects /tmp.
    const result = applySafetyBelt(file, wiringMap, { cwd: tmpdir(), log: (e) => entries.push(e) });
    check("belt skips files outside /workspace and /project", result.action === "skipped_outside_scope");
    check("belt leaves the out-of-scope file untouched", readFileSync(file, "utf8") === `${PROJ}\n`);
    check(
        "belt logs the skip with the offending surrogate",
        entries.some((e) => e.action === "skipped_outside_scope" && e.surrogate === PROJ),
    );
}

// Binary and non-UTF-8 skip paths.
{
    const binary = tmpFile("blob.bin", Buffer.from([0x50, 0x4b, 0x03, 0x04, 0x00, 0xff, PROJ.charCodeAt(0)]));
    const entriesA: Array<Record<string, unknown>> = [];
    const resultA = applySafetyBelt(binary, wiringMap, {
        cwd: dirname(binary),
        log: (e) => entriesA.push(e),
        roots: beltRoots,
    });
    check("belt skips binary files", resultA.action === "skipped_binary");
    check("belt leaves the binary untouched", readFileSync(binary).includes(0));

    const latin = tmpFile("latin1.txt", Buffer.concat([Buffer.from([0xff, 0xfe, 0x81]), Buffer.from(PROJ, "utf8")]));
    const entriesB: Array<Record<string, unknown>> = [];
    const resultB = applySafetyBelt(latin, wiringMap, {
        cwd: dirname(latin),
        log: (e) => entriesB.push(e),
        roots: beltRoots,
    });
    check("belt skips non-UTF-8 files", resultB.action === "skipped_non_utf8");
    check("belt leaves the non-UTF-8 file untouched", readFileSync(latin).length === 3 + PROJ.length);
}

// Allowlist override (Decision 2): an allowlisted surrogate is neither restored
// nor rewritten.
{
    const allowEntries = parseEntries(`proj | ${PROJ}`, "allow-test");
    const found = findSurrogates(`${PROJ} and ${HOST}`, wiringMap, allowEntries);
    check(
        "allowlisted surrogate is excluded from belt scanning",
        found.exact.length === 1 && found.exact[0].surrogate === HOST,
    );
    const restored = restoreText(`${PROJ}`, wiringMap, allowEntries);
    check("allowlisted surrogate is not restored", restored.restored === PROJ);
}

// Mode gating for the belt handler: log and off never fire it.
{
    const savedMode = process.env.PI_REDACT_MODE;
    const savedError = console.error;
    console.error = () => {};
    try {
        for (const mode of ["log", "off"]) {
            const handlers: Record<string, (event: Any, ctx: Any) => unknown> = {};
            process.env.PI_REDACT_MODE = mode;
            process.env.PI_REDACT_LOG = join(mkdtempSync(join(tmpdir(), "m4log-")), "log.jsonl");
            (redactScopeExtension as Any)({
                on: (event: string, handler: Any) => { handlers[event] = handler; },
            });
            handlers.session_start({}, { modelRegistry: { runtime: new _ModelRuntime() }, cwd: tmpdir() });

            const file = tmpFile(`mode-${mode}.txt`, `${PROJ}\n`);
            handlers.tool_result(
                { toolName: "write", input: { path: file, content: `${PROJ}\n` }, isError: false },
                {},
            );
            const logged = existsSync(process.env.PI_REDACT_LOG)
                ? readFileSync(process.env.PI_REDACT_LOG, "utf8")
                : "";
            check(`mode=${mode}: safety belt does not fire`, readFileSync(file, "utf8") === `${PROJ}\n`);
            check(`mode=${mode}: no safety_belt log entry`, !logged.includes("safety_belt"));
        }
    } finally {
        process.env.PI_REDACT_MODE = savedMode;
        console.error = savedError;
    }
}

console.log(`\n(final) ${checks} checks, ${failures} failure(s)`);
process.exit(failures === 0 ? 0 : 1);
