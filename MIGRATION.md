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
first end-to-end exercise of that path.

SDLC status notes for the removed obs workstream live in the working tree only;
`docs/` is gitignored by design. Un-ignoring `docs/sdlc/` is a one-line follow-up
if a clone ever needs them.

### What observability exists now

Only the router log planned for Phase 2 (`router.log`): query, retrieved
shortlist, and whether the finally invoked skill was in it. The dashboard,
SSE feed, memory sampler, and used-feedback loop are gone with no replacement.
