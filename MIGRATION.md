# Migration notes

Changes that alter how the playground container is configured, where its data
lives, or which services it depends on. Keep this file current as the Ollama
cutover proceeds; later phases append their own sections.

## Observability removed (Phase 1.5)

`tooling/obs/` is gone. It held a JSONL event emitter, a Starlette dashboard,
an embed-server memory sampler, a `mark-used` CLI, and a pytest suite. None of
it is in the repo any more, and no compose service, port binding, Dockerfile
line, or entrypoint line refers to it.

### `search-kb` Tier 1 is unchanged

The local vector search never lived in `tooling/obs/`. Its entry point was an
entrypoint-generated symlink:

```
tooling/scripts/search-kb-memory.py  ->  tooling/obs/search_wrapper.py
```

That path is now a committed real file. It forwards argv to the submodule
script, replays stdout and stderr, and returns the same exit code. The
`--context` interpolation (`0.7 * query + 0.3 * context`) and the exact-term
boost live in the submodule and were not touched. Output for two baseline
queries, one of them with `--context`, is byte-identical before and after.

The script is no longer generated at container start:

- `.gitignore` no longer ignores `tooling/scripts/search-kb-memory.py`.
- The entrypoint's `SCRIPT_SYMLINKS` no longer creates it. `load-kb-to-memory.py`
  is still generated.

### Event log is orphan history

`.agent/obs/events.jsonl` remains on disk because `.agent/` is gitignored
runtime data and the file is history. Nothing writes to it now.

Recorded at removal:

| Field | Value |
|---|---|
| Last write (mtime) | 2026-12-01 22:46:04 +0800 |
| Size | 998,217 bytes |
| Lines | 1,429 |

Verified after the change: running `search-kb-memory.py` and the command the
`resume-handoff` hook uses left both the mtime and the line count unchanged.

The `resume-handoff` extension is untouched. It still runs its KB-gotcha search
and still injects hints; it simply no longer produces an obs event as a side
effect. Verification was command-level (its exact search command exits 0); the
extension host itself was not run, so a live agent turn in Phase 3 will be the
first end-to-end exercise of that path. (Superseded 2026-12-02: the extension
was removed, see *resume-handoff extension removed*.)

SDLC status notes for the removed obs workstream live in the working tree only;
`docs/` is gitignored by design. Un-ignoring `docs/sdlc/` is a one-line follow-up
if a clone ever needs them.

### What observability exists now

Only the router log planned for Phase 2 (`router.log`): query, retrieved
shortlist, and whether the finally invoked skill was in it. The dashboard,
SSE feed, memory sampler, and used-feedback loop are gone with no replacement.

## Skill router (Phase 2)

The skill router uses FTS5 over each skill's name, description, and three to
five hand-written routing intents. It has no embedding index and no dependency
on the embed-server; a shortlist can be built in memory from the manifests.

Measurement lives in `tooling/router/eval/`. The 50-case labeled set is frozen:
`prompts.jsonl` sha256
`0dbf50cc4c86ee6ddaf87aa2c0647db3da5fe817f6473ca7adec1bfb623811dc`.

| Arm | Retrieval text | recall@5 | top-1 |
|---|---|---|---|
| A | name + description | 0.900 | 0.800 |
| B1 | name + description + intents | 1.000 | 1.000 |
| B1, near-duplicate intents removed | same | 1.000 | 1.000 |

The B1 gate passed, so the embedding router was not built.

The 50-case labeled set was written by the same operator that wrote the routing
intents; absolute Part B numbers are optimistic. Real validation is router.log
over usage, not this set.

### Router index

Router index is built in memory from `routing.yaml` at startup; no committed
artifact — the index is trivially cheap and would go stale on intent edits.
`tooling/indexes/` remains available if a future larger catalog needs one.

### Hook modes

`tooling/router/config.json` selects the mode and `k`:

| Mode | Behaviour |
|---|---|
| `off` | no filter, no log |
| `shadow` | compute the shortlist, log it, leave the system prompt untouched (default) |
| `active` | compute, log, and keep only the top-k skills |

Default `k` is 8. `SKILL_ROUTER_MODE`, `SKILL_ROUTER_K`, and `SKILL_ROUTER_LOG`
override the file. Active mode never passes zero skills: an empty shortlist or
`k >= catalog size` passes every skill.

Per-turn log line at `/workspace/dev/router.log`:

```json
{"ts":"...","mode":"shadow","query":"...","shortlist":["..."],"k":8,"invoked":null,"hit":false}
```

Shadow is the default because a changing skills section can invalidate the
provider prompt cache. The cache-cost measurement is a Phase 3 gate: run a fixed
scripted session with the full skill list and with the shortlist, compare prompt
tokens and cache-read tokens from the usage records, and only then enable
`active`.

## Chat provider (Phase 3a)

Chat now reaches Ollama Cloud directly at `https://ollama.com/v1` with
`OLLAMA_API_KEY` as the only credential. Provider id `ollama-cloud`, model
`deepseek-v4.1-flash`. No local Ollama binary is in the path (it is removed in
Phase 3c), and no `ollama signin` browser state is needed.

The existing agent directory was merged narrowly rather than overwritten:

- `defaultProvider` flipped from `ollama` to `ollama-cloud`, and `defaultModel`
  set to `deepseek-v4.1-flash` because the cloud provider does not expose the
  old `:cloud` alias. Every other key (`packages`, `tuiMode`,
  `lastChangelogVersion`) was preserved.
- The `ollama-cloud` provider entry was added to `models.json`, keeping the old
  `ollama` entry as an unused fallback until Phase 3c.
- Timestamped backups were written beside both files.

A live probe resolved `provider=ollama-cloud`, `baseUrl=https://ollama.com/v1`,
`id=deepseek-v4.1-flash`. The first two authenticated `/v1/chat/completions`
calls returned 401 immediately after the key was supplied; a retry seconds
later returned 200 without changing the config, so `authHeader` was not needed.

## Router cache measurement (Phase 3b)

Fixed 7-turn session at `/workspace/dev/router-cache/session.jsonl`, sha256
`77e0362a1f1b5b251f189a2657066dece6de61ef92ca3424bb4d70a7c63cb7e3`. Each turn
ran as its own `pi -p` process continuing one session id, with `--tools read`
and a constant instruction not to read files, so the two arms differ only in
the skills section. `notices.cacheMisses`/`cacheWarming` were enabled and
`cacheWarming` was set to `off` for the runs. Cost is not exposed: the model
entry carries no price metadata and `totalFromProvider` is false.

Warm pair (second run of each mode), per-turn prompt tokens:

| Turn | A prompt | A cache | A billable | B prompt | B cache | B billable |
|---|---|---|---|---|---|---|
| 1 | 7,863 | 7,808 | 55 | 4,405 | 4,352 | 53 |
| 2 | 8,707 | 8,576 | 131 | 5,278 | 4,480 | 798 |
| 3 | 10,968 | 10,880 | 88 | 7,563 | 4,352 | 3,211 |
| 4 | 12,245 | 12,160 | 85 | 8,663 | 4,352 | 4,311 |
| 5 | 13,533 | 13,440 | 93 | 10,031 | 4,736 | 5,295 |
| 6 | 14,885 | 14,848 | 37 | 11,404 | 4,736 | 6,668 |
| 7 | 15,925 | 15,872 | 53 | 12,090 | 4,224 | 7,866 |
| **Total** | **84,126** | **83,584** | **542** | **59,434** | **31,232** | **28,202** |

`billable` is non-cached input, the tokens billed at the full input rate.

**Decision: stay shadow.** Active lowers total prompt tokens by 29% but raises
full-price input from 542 to 28,202, because the skills section changes every
turn and the prefix cache does not survive past that point. The endpoint's
`prompt_tokens_details.cached_tokens` collapses from ~84k to ~31k. The rule
(B_billable > A_billable) is met, so the default stays `shadow`.

The two definitions of billable point opposite ways. Counting cache reads at
the full input rate, B is 29% cheaper. Counting only non-cached input, B is 52×
more expensive.

Cache measurement was token-based; Ollama Cloud pricing is not exposed via the
API (`totalFromProvider: false`). The shadow recommendation holds under any
cache-read rate below 52.8% of full input rate, which is the crossover computed
from the 3b data. If Ollama Cloud pricing changes such that cache reads exceed
52.8%, re-run the 3b harness (`/workspace/dev/router-cache/`).

The per-turn billable-input penalty of active mode grows with session length
(turn 1: ~1x, turn 4: ~50x, turn 7: ~148x) because the skills block invalidates
the prefix cache, and everything downstream, including accumulated
conversation, re-bills at full price. Shadow amortizes to near-zero marginal
cost per turn.

If routing is ever needed despite the cache cost (e.g., a larger catalog where
the skills section becomes a real capacity concern), the zero-cache-cost
fallback is `disable-model-invocation: true` on low-frequency skills plus
`/skill:name` access. This removes distractors without changing the skills
section per turn.

Method note: the first attempt used `--no-tools`, and Pi then omits the skills
section entirely, so both arms had identical prompts and the comparison
measured nothing. The measured runs use `--tools read`; a probe confirmed the
skills section is present and usage confirmed the active filter changes the
request.

## Phase 3c — cutover state

Date: 2026-12-02.

- **Chat:** Ollama Cloud direct (`ollama-cloud`, `deepseek-v4.1-flash`,
  `OLLAMA_API_KEY`). No local runtime in the path.
- **Local binary:** removed from the Dockerfile, entrypoint, and bashrc. The
  running container still carries it until the tooling image is rebuilt; after
  that `which ollama` returns nothing. Expected image delta is about 40 MB (the
  binary was 40 MB inside a 1.2 GB image). `~/.ollama` was already empty of
  models.
- **Web tools:** `pi-web-search-lite` (MIT) replaces `@ollama/pi-web-search`.
  Tool names are unchanged. `web_fetch` works without a key (html -> jina).
  `web_search` needs `TAVILY_API_KEY` (or another provider's env var) and fails
  with an explicit `provider "tavily" is missing an API key` message otherwise.
  The config is `tooling/config/pi/agent/pi-web-search-lite/config.json`.

  pi-web-search-lite reads provider keys from environment variables directly;
  the `"env:NAME"` form is not valid in `apiKeys`. To supply a Tavily key: set
  `TAVILY_API_KEY` in the container environment (env takes precedence over
  `config.apiKeys.tavily`). The config file lives at
  `<agent-dir>/pi-web-search-lite/config.json`, not
  `~/.pi/agent/web-search.json`.
- **Router:** shadow, permanent default. `router.log` keeps appending.
- **docs/:** still gitignored; the SDLC status notes from Phase 1.5 exist only
  in the working tree.

### tooling/extensions

- `logging.ts` is a library module (factory export), not an extension. Imported
  by `subagent/index.ts` via `../logging.js` and deployed to
  `~/.pi/agent/extensions/` by the Dockerfile alongside `subagent/` and
  `agents/`. Do not copy it to project scope; it is not project-managed.

### Known issues not fixed in Phase 3

- `resume-handoff.sh`, referenced by `tooling/extensions/resume-handoff.ts`, was
  never present in this repo or the skill submodule (`git log --all` finds no
  such path). An `existsSync` guard is now in place, so the failure is silent
  and handoff injection is skipped. The feature itself is still missing; the
  real fix is a separate task. (Superseded 2026-12-02: the extension was
  removed instead, see *resume-handoff extension removed*.)
- Testbed: gate 1's local LLM extraction now returns `None` and emits `E004`,
  then falls back to the keyword parser. `test_contracts.py` asserts that
  fallback path. No action taken (testbed is out of scope).

## Post-rebuild cleanup (2026-12-02)

### Memory was silently dead: better-sqlite3 addon drift

`pi-hermes-memory@0.11.0` requires `better-sqlite3 ^13.0.3`, whose
`lib/database.js` calls `addon.initialize(...)`. The Dockerfile compiled and
injected `better-sqlite3@12.11.1`, whose addon exports `Database`, `Statement`,
`StatementIterator`, `Backup` and `setErrorConstructor` but no `initialize`.
Every database open therefore threw `TypeError: addon.initialize is not a
function`, which disabled persistent memory, session search, live session
indexing and secret scanning. It surfaced only as a warning:

```
⚠️ Live session indexing failed: addon.initialize is not a function
```

Nothing pinned the extension (empty `dependencies`, an unversioned
`pi install` in the Dockerfile, an unversioned `npm:` entry in
`settings.json`), and the entrypoint ran `pi update --extensions` on every
start, so the extension could float past the addon that was baked into the
image.

Fixes: the builder stage now compiles `better-sqlite3@13.2.0`, the build fails
if `addon.initialize` is missing, and `pi-hermes-memory` is pinned to `0.11.0`
(the current `latest`) at build time.

### Extension updates are rebuild-managed

Extension versions are pinned at image build. Updates require a rebuild. The
previous auto-update in `entrypoint-wrapper.sh` was removed because it caused
better-sqlite3 ABI drift (native addon 12.11.1 vs extension requiring 13.x).
The Dockerfile builder now includes a guard that fails the build if
`addon.initialize` is missing.

### resume-handoff is project scope only

`resume-handoff.ts` was registered twice: explicitly in
`/project/.pi/settings.json` and auto-loaded from `~/.pi/agent/extensions/` via
a Dockerfile `COPY`. Both copies were byte-identical, and each kept its own
`pendingKbHints` and registered its own `before_agent_start`, so two
`## KB Gotchas Matching This Issue` blocks were injected from the second turn
of a session onward. The user-level `COPY` is gone; project-scope registration
is kept, because the extension hardcodes
`/project/.pi/skills/distill-and-index/resume-handoff.sh` and only makes sense
inside this project. (Superseded 2026-12-02: the extension was removed, see
*resume-handoff extension removed*.)

### Skills bridge no longer creates a self-referential symlink

`/workspace` and `/project` are two bind mounts of the same directory, so the
entrypoint's `readlink -f` string comparison saw `/workspace` vs `/project` as
different trees. It then ran the bridge branch, `rm -rf`'d the real
`/workspace/.pi/skills` and replaced it with
`/project/.pi/skills -> /project/.pi/skills`, printing `Too many levels of
symbolic links` on every turn. The guard now compares `stat -Lc '%d:%i'`
(device:inode) and fails closed: if either path cannot be inspected it skips
the bridge rather than delete a live tree.

### resume-handoff extension removed

Deleted `tooling/extensions/resume-handoff.ts`, the registration in
`tooling/config/pi/settings.json`, the deploy step in `entrypoint-wrapper.sh`,
and `tooling/config/settings.json` (an unreferenced leftover whose only content
was the same registration). `tooling/config/agents.md` no longer claims the
extension runs the pre-work KB search.

The deployed copy is not in the image's writable layer: it sits in the
volume-mounted `/project/.pi/extensions/`, so it survives a rebuild. The
entrypoint therefore deletes `resume-handoff.ts` from both
`/project/.pi/extensions/` and `~/.pi/agent/extensions/` at boot. Without that
step the file is an orphan that reloads the moment anything re-adds the
settings entry.

Why removal rather than another repair:

- The handoff half never worked. `resume-handoff.sh` exists in neither this
  repo nor the skill submodule (`git log --all` finds no such path), so
  `readHandoff()` returned `null` on every run and the 45 lines in
  `knowledgebase/handoffs/handoff.yaml` were never injected. The `existsSync`
  guard only hid the failure.
- The gotcha half was mostly inert. It matched `msg.role === "tool"` while
  current pi emits `role: "toolResult"`, so failed tool calls never reached the
  scan; only troubleshooting keywords in the user's own prompt did.
- It injected empty results. `searchKbGotchas()` rejects output containing
  `No results`, but the search script prints `Results: 0 candidates, top 3:`
  for an empty namespace, which passed the check. `knowledgebase/gotchas/` does
  not exist, so any triggered turn appended an empty `## KB Gotchas` section.

What went with it, deliberately: the post-turn gotcha search (inert per above)
and the `session_before_compact` hook that ran `load-kb-to-memory.py`. The
vector DB now refreshes only when the distill-and-index skill runs indexing
manually (`DISTILL_INDEX_ENABLED=1`). If that turns out to matter, lift the
re-index into its own small extension rather than restoring this one.

Verified after removal: a probe on `before_provider_request` across a full turn
(with an intentionally failing `cat`, plus troubleshooting wording in the
prompt) shows zero `## KB Gotchas Matching This Issue` headers, zero
`Pending Handoff from Previous Session` headers, an unchanged skill count of
31, and empty stderr. The only remaining mention of the extension was the
image-baked `/home/tool/.pi/agent/AGENTS.md`, which is built from
`tooling/config/agents.md`; the repo copy is fixed, so a rebuild clears it.

### redact-scope covers hookless provider calls (2026-12-03)

`before_provider_request` only fires when the caller passes `onPayload`, which
`/bug`, codemode and other extensions do not. The extension now wraps the four
terminal methods on the private `_ModelRuntime` behind `ctx.modelRegistry`
(`stream`, `streamSimple`, `classify`, `generateImages`), passing through when
`onPayload` is present so the hook stays the single redaction point for the
agent loop. Full path table in `tooling/redaction/README.md`.

Fail-closed: if the runtime surface does not match the expected shape the
extension loads inert, logs `GUARD_UNAVAILABLE`, and skips registering the
provider hook as well.

Upstream issue pending: `/bug` should pass `onPayload` through its summarization
`requestOptions`, which would remove the need for the runtime wrap on that path.

### redact-scope M5: operator docs, status command, end-to-end verification (2026-12-03)

- Design record: `tooling/redaction/design.md` carries a status header stating that
  the implementation is authoritative (8-hex surrogates, category column, regex
  support, runtime wrap, TypeScript restorer, belt in `tool_result` only). It lives
  beside the code because `docs/` is gitignored in this repo.
- Operator docs completed in `tooling/redaction/README.md`: coverage table, non-goals,
  scope format and rails, allowlist, log-mode workflow, the coverage-gap reading of
  `safety_belt` rewrites, known gaps, key rotation, `redact-status`.
- `tooling/redaction/status.ts` plus a `redact-status` shim (there is no justfile or
  Makefile in this repo) prints mode, scope/key/matches state, log time range,
  per-context counts, coverage-gap signals and the top surrogates.
- Known gaps recorded: bash write targets are not scanned (exact surrogates in
  `bash.command` are restored pre-execution; constructed ones evade both layers);
  `toolCall.arguments` in the session JSONL still hold surrogates by design;
  `tool_result` content is emitted pre-rewrite; the belt fires only in `on` mode.
- End-to-end verification: one `on`-mode session across four turns (KB lookup, file
  edit, skill use, truncated write) with wire dumps, on-disk files, transcript,
  router log and safety-belt log all asserted.
- Publishability pass before the first public push: the unit suite no longer reads
  `.pi/redaction/matches.jsonl` (corpus surrogates are minted in-test with a pinned
  key) and the safety-belt tests inject a temp root, so `node tooling/redaction/test.ts`
  runs on a fresh clone; fixture identifiers were swapped for neutral examples
  (`project-prod`, `srv01-jump.corp`, `example.local`, `172.20.1.x`); `dev/` is
  gitignored; `replay.ts` prints usage instead of reading a machine-specific fixture.
