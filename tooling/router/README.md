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
