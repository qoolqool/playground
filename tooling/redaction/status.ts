/**
 * redact-status: one-shot report over the redaction log.
 *
 * No daemon, no dashboard, no TUI. It reads what the extension already wrote and
 * prints counts, the log's time range, the coverage-gap signals (safety-belt
 * rewrites), and the most frequent surrogates.
 *
 *   node tooling/redaction/status.ts        # or: tooling/redaction/redact-status
 *
 * Exit codes: 0 report printed (even when the log is missing), 2 config error.
 */

import { existsSync } from "node:fs";
import { readFileSync } from "node:fs";

import { loadConfig, loadMatches } from "../extensions/redact-scope.ts";

// Mirrors the extension's default; PI_REDACT_KEYFILE wins when set.
const DEFAULT_KEY_PATH = "/project/.pi/redaction/key";

interface Row {
    ts?: string;
    context?: string;
    action?: string;
    where?: string;
    kind?: string;
    via?: string;
    real?: string;
    surrogate?: string;
    derived?: string;
    path?: string;
    position?: number;
    rewrote?: number;
    warned?: number;
    bytes_changed?: number;
    mode?: string;
}

const LOG_PATH = process.env.PI_REDACT_LOG ?? "/project/.pi/redaction/log.jsonl";
const MATCHES_PATH = process.env.PI_REDACT_MATCHES ?? "/project/.pi/redaction/matches.jsonl";

function readLog(path: string): Row[] {
    if (!existsSync(path)) return [];
    const rows: Row[] = [];
    for (const line of readFileSync(path, "utf8").split("\n")) {
        const trimmed = line.trim();
        if (!trimmed) continue;
        try {
            rows.push(JSON.parse(trimmed) as Row);
        } catch {
            /* skip a torn line */
        }
    }
    return rows;
}

const cfg = loadConfig({ mode: (process.env.PI_REDACT_MODE as never) ?? undefined });
const rows = readLog(LOG_PATH);

const modeFromLog = [...rows].reverse().find((r) => typeof r.mode === "string")?.mode;
const mode = process.env.PI_REDACT_MODE ?? modeFromLog ?? "log";
const keyPath = process.env.PI_REDACT_KEYFILE ?? DEFAULT_KEY_PATH;
const keyPresent = existsSync(keyPath);
const matches = loadMatches(MATCHES_PATH);

console.log("redact-status");
console.log("=".repeat(64));
const modeSource = process.env.PI_REDACT_MODE
    ? "from PI_REDACT_MODE"
    : modeFromLog
      ? "from the log"
      : rows.some((r) => r.context)
        ? "unknown — this log has only restore/belt entries; set PI_REDACT_MODE"
        : "default";
console.log(`mode              ${mode} (${modeSource})`);
console.log(`scope             ${cfg ? `${cfg.terms.length} entries (${cfg.terms.filter((t) => t.kind === "literal").length} literal, ${cfg.regexCount} regex) at ${cfg.scopePath}` : "NOT FOUND — redaction is off"}`);
console.log(`allowlist         ${cfg ? `${cfg.allow.length} entries at ${cfg.allowPath}` : "-"}`);
console.log(`key               ${keyPresent ? `present (${keyPath})` : `MISSING (${keyPath}) — historical surrogates are unmappable`}`);
console.log(`matches.jsonl     ${matches.size} surrogate→real pairs (${MATCHES_PATH})`);
console.log(`log               ${rows.length} entries (${LOG_PATH})`);

if (rows.length === 0) {
    console.log("\nno log yet — run a turn in log mode, or point PI_REDACT_LOG at a log file");
    process.exit(0);
}

const stamps = rows.map((r) => r.ts).filter((t): t is string => typeof t === "string").sort();
console.log(`log time range    ${stamps[0]} → ${stamps[stamps.length - 1]}`);

// --- per-context counts ---------------------------------------------------
const counts = new Map<string, number>();
const bump = (key: string): void => void counts.set(key, (counts.get(key) ?? 0) + 1);

for (const row of rows) {
    if (row.context === "safety_belt") {
        if (row.action) bump(`safety_belt.${row.action}`);
        else if (typeof row.rewrote === "number") bump("safety_belt.summary");
        continue;
    }
    if (row.context === "message_end" || row.context === "tool_call") {
        bump(`${row.context}.derived${row.derived === undefined ? "" : " (warned)"}`);
        continue;
    }
    if (row.where) bump("redacted");
}

console.log("\ncounts");
for (const [key, value] of [...counts.entries()].sort((a, b) => b[1] - a[1])) {
    console.log(`  ${key.padEnd(34)} ${value}`);
}

// --- coverage-gap signals -------------------------------------------------
const rewrites = rows.filter((r) => r.context === "safety_belt" && r.action === "rewrote");
console.log("\ncoverage-gap signals (safety_belt rewrote)");
if (rewrites.length === 0) {
    console.log("  0 coverage-gap signals. A rewrite means tool_call missed an exact");
    console.log("  surrogate in a write/edit path — treat any entry here as a bug report.");
} else {
    for (const row of rewrites) {
        console.log(`  ${row.ts}  ${row.path}`);
        console.log(`      ${row.surrogate} → ${row.real}`);
    }
}

// --- top surrogates -------------------------------------------------------
const freq = new Map<string, number>();
for (const row of rows) {
    if (row.surrogate && !row.context) freq.set(row.surrogate, (freq.get(row.surrogate) ?? 0) + 1);
}
console.log("\ntop surrogates (what the model saw most)");
if (freq.size === 0) {
    console.log("  none recorded (redaction entries are only written in log mode)");
} else {
    for (const [surrogate, n] of [...freq.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10)) {
        console.log(`  ${surrogate.padEnd(18)} ${String(n).padStart(4)}×`);
    }
}

if (cfg) cfg.warnings.forEach((w) => console.log(`\nwarn  ${w}`));
