/**
 * skill-router: compute a skill shortlist for each user turn.
 *
 * Modes (tooling/router/config.json, overridable by env):
 *   off     do nothing, write nothing
 *   shadow  compute and log the shortlist, leave the system prompt untouched
 *   active  compute, log, and replace the skills section with the top-k
 *
 * Default is shadow. Per-turn log line (JSONL):
 *   {"ts","mode","query","shortlist","k","invoked","hit"}
 *
 * The shortlist comes from tooling/router/route.py, the same FTS5 retriever the
 * offline evaluation measures. Keeping one implementation avoids a TypeScript
 * BM25 that drifts from the measured arm.
 *
 * Safety rules in active mode: an empty shortlist passes every skill, k >= the
 * catalog size passes every skill, and a filter that would remove everything is
 * ignored. The hook never passes zero skills.
 *
 * "invoked" is derived from the read tool: when the agent reads a SKILL.md, the
 * parent directory name is matched against the loaded skills. A skill invoked
 * another way (a `/skill:name` command) is picked up from the input event.
 */
import { spawnSync } from "node:child_process";
import { appendFileSync, mkdirSync, readFileSync } from "node:fs";
import { basename, dirname } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const ROUTER_DIR = "/project/tooling/router";
const ROUTE_SCRIPT = `${ROUTER_DIR}/route.py`;
const CONFIG_PATH = `${ROUTER_DIR}/config.json`;
const DEFAULT_K = 8;
const DEFAULT_LOG = "/workspace/dev/router.log";
const ROUTE_TIMEOUT_MS = 5000;

type RouterMode = "off" | "shadow" | "active";

interface RouterConfig {
    mode: RouterMode;
    k: number;
    logPath: string;
}

interface PendingTurn {
    ts: string;
    mode: RouterMode;
    query: string;
    shortlist: string[];
    k: number;
    invoked: string | null;
    logPath: string;
    /** SKILL.md parent directory name -> skill name */
    skillDirs: Map<string, string>;
}

interface RouteResult {
    shortlist: string[];
    catalogSize: number;
}

let pending: PendingTurn | null = null;
let commandInvoked: string | null = null;

function readConfig(): RouterConfig {
    let file: Record<string, unknown> = {};
    try {
        file = JSON.parse(readFileSync(CONFIG_PATH, "utf8")) as Record<string, unknown>;
    } catch {
        // Missing or malformed config: shadow is the safe default.
    }

    const modeRaw = String(process.env.SKILL_ROUTER_MODE ?? file.mode ?? "shadow");
    const mode: RouterMode =
        modeRaw === "off" || modeRaw === "active" ? modeRaw : "shadow";

    const kRaw = Number(process.env.SKILL_ROUTER_K ?? file.k ?? DEFAULT_K);
    const k = Number.isFinite(kRaw) && kRaw > 0 ? Math.floor(kRaw) : DEFAULT_K;

    const logPath =
        process.env.SKILL_ROUTER_LOG ??
        (typeof file.log_path === "string" ? file.log_path : DEFAULT_LOG);

    return { mode, k, logPath };
}

function route(query: string, k: number): RouteResult | null {
    const proc = spawnSync("python3", [ROUTE_SCRIPT, "--k", String(k)], {
        input: query,
        encoding: "utf8",
        timeout: ROUTE_TIMEOUT_MS,
    });
    if (proc.error || proc.status !== 0 || !proc.stdout) return null;
    try {
        const data = JSON.parse(proc.stdout) as {
            shortlist?: unknown;
            catalog_size?: unknown;
        };
        if (!Array.isArray(data.shortlist)) return null;
        return {
            shortlist: data.shortlist.filter((item): item is string => typeof item === "string"),
            catalogSize: Number(data.catalog_size) || 0,
        };
    } catch {
        return null;
    }
}

export default function (pi: ExtensionAPI) {
    pi.on("input", (event) => {
        const match = /^\/skill:([\w-]+)/.exec(event.text.trim());
        if (match) commandInvoked = match[1];
    });

    pi.on("before_agent_start", (event) => {
        const cfg = readConfig();
        if (cfg.mode === "off") {
            pending = null;
            return;
        }
        if (event.messageType !== "user" || !event.prompt) return;

        const result = route(event.prompt, cfg.k);
        if (!result) return; // Fail open: routing errors never touch the prompt.

        const skills = event.systemPromptOptions.skills ?? [];
        const skillDirs = new Map<string, string>();
        for (const skill of skills) {
            skillDirs.set(basename(dirname(skill.filePath)), skill.name);
        }

        pending = {
            ts: new Date().toISOString(),
            mode: cfg.mode,
            query: event.prompt,
            shortlist: result.shortlist,
            k: cfg.k,
            invoked: commandInvoked,
            logPath: cfg.logPath,
            skillDirs,
        };
        commandInvoked = null;

        if (cfg.mode === "active") {
            const routeable = result.shortlist.length > 0 && cfg.k < result.catalogSize;
            if (routeable) {
                const allowed = new Set(result.shortlist);
                const filtered = skills.filter((skill) => allowed.has(skill.name));
                // Never pass zero skills: a filter that empties the list is ignored.
                if (filtered.length > 0) {
                    event.systemPromptOptions.skills = filtered;
                }
            }
        }
    });

    pi.on("tool_call", (event) => {
        if (!pending || event.toolName !== "read") return;
        const path = (event.input as { path?: unknown }).path;
        if (typeof path !== "string") return;
        const name = pending.skillDirs.get(basename(dirname(path)));
        if (name) pending.invoked = name;
    });

    // One line per run. pending is cleared so a retry or a continuation cannot
    // duplicate the record.
    pi.on("agent_end", () => {
        if (!pending) return;
        const record = {
            ts: pending.ts,
            mode: pending.mode,
            query: pending.query,
            shortlist: pending.shortlist,
            k: pending.k,
            invoked: pending.invoked,
            hit: pending.invoked !== null && pending.shortlist.includes(pending.invoked),
        };
        try {
            mkdirSync(dirname(pending.logPath), { recursive: true });
            appendFileSync(pending.logPath, `${JSON.stringify(record)}\n`, "utf8");
        } catch {
            // Logging must never break a turn.
        }
        pending = null;
    });
}
