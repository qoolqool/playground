# Skill router

Routes a user request to a shortlist of skills so the agent does not need every
skill description in the system prompt. Lexical only: SQLite FTS5 over each
skill's name, description, and `routing.yaml` intents. No embeddings, no network,
no index server.

## Manifest

`tooling/skills/<skill>/routing.yaml` sits beside `SKILL.md`:

```yaml
tier: read-only        # read-only | write | destructive (used by tier filtering)
intents:
  - "review this pull request"
  - "check this diff for bugs and security issues"
```

Four skills cannot carry a file beside `SKILL.md` because they live in a
submodule (`search-kb`, `distill-and-index`) or are installed by the skills CLI
at image build (`archify`, `caveman`). Their manifests live in
`tooling/router/routing-overrides/<skill-name>.yaml`.

## Evaluation

```bash
python3 tooling/router/eval/eval_fts5.py              # arm A: description only
python3 tooling/router/eval/eval_fts5.py --intents    # arm B1: + intents
python3 tooling/router/eval/eval_fts5.py --intents --deleak   # sensitivity check
```

`prompts.jsonl` is frozen; the script prints its SHA-256 on every run. See
`eval/results-*.txt` for the recorded results and `MIGRATION.md` for the gate
decision.

## Hook

`skill-router.ts` is copied to `.pi/extensions/` by the entrypoint and listed in
`tooling/config/pi/settings.json`. It calls `route.py` once per user turn and
logs a JSONL line to `/workspace/dev/router.log`:

```json
{"ts":"...","mode":"shadow","query":"...","shortlist":["..."],"k":8,"invoked":null,"hit":false}
```

`invoked` is the skill the agent loaded, detected from a `read` of its
`SKILL.md` (or from a `/skill:name` input). `hit` says whether that skill was in
the shortlist.

Modes are set in `config.json` (`off`, `shadow`, `active`) and default to
`shadow`, which computes and logs but does not change the system prompt. Active
mode passes every skill when the shortlist is empty or `k >= catalog size`, and
never passes zero skills.

```bash
# quick check of the retriever without pi
echo "turn this into slides" | python3 tooling/router/route.py --k 8
```

## Measurement prerequisites

The cache comparison depends on two Pi behaviours that are easy to miss:

- `--tools read` is required for the skills section to be advertised at all.
  `--no-tools` silently omits the section, so both arms become identical and the
  measurement is meaningless.
- `before_agent_start` probe handlers run before the router handler, so a probe
  that reads `event.systemPromptOptions.skills` sees the unfiltered list even in
  active mode. Measure by usage delta, not by inspecting the prompt.

See `MIGRATION.md` for the Phase 3b numbers and the shadow-permanent decision.
