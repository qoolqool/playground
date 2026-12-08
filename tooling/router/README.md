# Skill router

Routes a user request to a shortlist of skills so the agent does not need every
skill description in the system prompt. Lexical only: SQLite FTS5 over each
skill's name, description, and `routing.yaml` intents. No embeddings, no network,
no index server.

## Manifest

`agent-skills/skills/<skill>/routing.yaml` sits beside `SKILL.md`:

```yaml
tier: read-only        # read-only | write | destructive (used by tier filtering)
intents:
  - "review this pull request"
  - "check this diff for bugs and security issues"
```

Every skill in the private clone carries its own `routing.yaml`. Two skills
cannot, because they are installed by the skills CLI at image build rather than
cloned (`archify`, `caveman`). Their manifests live in
`tooling/router/routing-overrides/<skill-name>.yaml`.

## Evaluation

```bash
python3 tooling/router/eval/eval_fts5.py              # arm A: description only
python3 tooling/router/eval/eval_fts5.py --intents    # arm B1: + intents
python3 tooling/router/eval/eval_fts5.py --intents --deleak   # sensitivity check
```

`prompts.jsonl` is frozen; the script prints its SHA-256 on every run. See
`eval/results-*.txt` for the recorded results and `MIGRATION.md` for the gate
decision. The harness takes its skill directories from `route.py`, not from a
copy of the list: when it had its own copy it silently scored the deleted
tracked skills and every arm collapsed to 0.06 recall.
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

## Verify the wiring

`tooling/router/verify.sh` checks the chain end to end and exits non-zero on a
break: the retriever returns a usable shortlist; the catalog names match the
skills pi actually loads; the copied hook is in sync with this directory and
registered in `.pi/settings.json`; the per-turn log agrees with `config.json`.

```bash
tooling/router/verify.sh --measure   # + recorded prompt cost of the newest session
tooling/router/verify.sh --eval      # + offline accuracy run
```

Check 2 is the one that catches silent breakage. A skill whose `SKILL.md` name
disagrees with its directory name is routed under a name pi never passes, so it
burns a shortlist slot and can never be selected. That is exactly what happened
while the baseline kept a copy of `install-kb-cli` under the older name `kb`:
the catalog held both, and only one of them existed as far as pi was concerned.
The copies are gone and the labels now say `install-kb-cli`.

Two things this script deliberately reports as warnings rather than failures:

- `invoked` fires on very few turns (2 of 106 at the time of writing), because
the agent reaches many `SKILL.md` files through `grep`/`bash` rather than the
`read` tool. Hit rate is not measurable until that detection is widened.
- In `shadow` mode the router does not touch the prompt at all, so it cannot
change token use. Do not switch to `active` to save tokens: the skills section
would change every turn, and Pi bills a changed section as a cache miss, which
rebills the whole transcript prefix instead of the ~1.7k tokens saved.

## Measurement prerequisites

The cache comparison depends on two Pi behaviours that are easy to miss:

- `--tools read` is required for the skills section to be advertised at all.
  `--no-tools` silently omits the section, so both arms become identical and the
  measurement is meaningless.
- `before_agent_start` probe handlers run before the router handler, so a probe
  that reads `event.systemPromptOptions.skills` sees the unfiltered list even in
  active mode. Measure by usage delta, not by inspecting the prompt.

See `MIGRATION.md` for the Phase 3b numbers and the shadow-permanent decision.
