# Stage checks

A stage hands off only when its gate says `pass`. The gate is one script,
`stage_check.py`, invoked with a sequence and a stage name.

```bash
python3 factory/checks/stage_check.py knowledge 20_validate
python3 factory/checks/stage_check.py --status            # every sequence
python3 factory/checks/stage_check.py --status knowledge  # one sequence
```

## What it writes

`check.md` in the stage folder. Line 1 is `pass`, `fail`, or `skip`, followed by
the gate name, a UTC timestamp, the reason, and any detail lines. Exit code
matches: 0, 1, 2.

## Why three states and not two

`skip` exists because two stages of the knowledge sequence are dormant: indexing
is behind `DISTILL_INDEX_ENABLED=1` pending a redesign. A gate that "passes"
because nothing was required would authorise a downstream stage that has nothing
to work with. A gate that "fails" would report a defect the operator did not
cause. `skip` says: no work was required, no handoff is authorised.

## Which bundle a gate checks

Every knowledge gate resolves the context first, through
`tooling/scripts/kb_paths.py`:

| Context | Bundle | Index |
|---------|--------|-------|
| baseline (no project mounted) | `/project/knowledgebase/` | `/project/.agent/agentdb.sqlite3` |
| project (`/workspace` mounted) | `/workspace/knowledgebase/` | `/workspace/.agent/agentdb.sqlite3` |

`--root` moves the baseline for tests; `ICM_PROJECT_DIR` and `ICM_BASELINE_DIR`
move both. The gates print the resolved context in `check.md` so a verdict can
never be read against the wrong bundle.

## Adding a gate

1. Write `gate_<stage>(root, stage) -> (status, reason, details)`.
2. Return `pass`, `fail`, or `skip` with a reason a stranger can act on.
3. Register it in `GATES`.
4. Keep it read-only. Write only `check.md` and your own stage report.
5. Fail when you cannot check. A gate that cannot reach its validator must not
   return `pass`.

## Gotchas

- `kb validate knowledgebase` is not usable as a gate. The installed CLI imports
  `app.okf` without putting `tooling/central-kb` on `sys.path`, so it raises
  `ModuleNotFoundError: No module named 'app'`, and when it does run it prints
  errors without a non-zero exit. The gate imports the validator directly.
- The parser in `tooling/central-kb/app/okf.py` was written for OKF v0.1: it
  rejects any `.md` without frontmatter or without `type`. v0.3 says such a file
  is simply not a concept. The gate therefore implements v0.3 conformance
  itself (frontmatter parses as a YAML mapping, reserved files follow their
  rules) and does not call that validator.
- `20_validate` classifies every `.md` first: concept (frontmatter with a
  non-empty `type`), not-a-concept (skipped with a warning), or malformed
  (error). Only concepts are field-checked, so a `README.md` inside a bundle no
  longer fails it.
- The field, folder and version checks come from `factory/okf/entry-contract.md`,
  `factory/vocabularies/knowledge-types.md` and `factory/okf/version.txt`.
  Editing any of them changes what `20_validate` accepts.
- `--root` moves the baseline for a fixture, but the context resolver still looks
  at `ICM_PROJECT_DIR`. When testing outside the normal container layout, set
  `ICM_PROJECT_DIR` to the same fixture path, otherwise `/workspace` is treated
  as a mounted project and the gate checks the wrong bundle.
- `check.md` is gitignored. It records a run, not a decision.
- Do not put a symlink where a tracked script is expected. A file-write tool
  follows the link and edits the target, which for `tooling/scripts/` means
  editing the `skill-marketplace` submodule. `load-kb-to-memory.py` was a symlink
  once; it is a real file now for this reason.
