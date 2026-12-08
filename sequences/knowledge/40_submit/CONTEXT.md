# Stage 40: submit

Push validated entries to the shared Central KB so other projects can find them.
Dormant unless `DISTILL_INDEX_ENABLED=1`.

> Paths are relative to this file. Repo root is `../../../`.

## Inputs

| Source | File / Location | Section / Scope | Why |
|--------|-----------------|-----------------|-----|
| Previous stage | `../30_index/check.md` | line 1 | must read `pass` |
| Working (this run) | `<context>/knowledgebase/` (`kb_paths.py kb`) | every `.md` except reserved | what gets submitted |
| Reference (every run) | `../../../factory/templates/receipt.md` | `40_submit` keys | receipt shape the gate reads |
| Tool | `kb` CLI | `submit`, `health` | transport |
| Config | environment | `CENTRAL_KB_PROJECT`, `CENTRAL_KB_URL` | namespace and target |
| Background | `../../../doc/central-kb.md` | full file | server model, scopes |

## Process

1. Confirm `../30_index/check.md` says `pass`. A skipped index authorises
   nothing here.
2. Confirm `kb health` succeeds in this run. Record the result; do not carry a
   previous run's `ok` forward.
3. Submit:

   ```bash
   kb submit --project "$CENTRAL_KB_PROJECT"
   ```

4. Read the per-entry verdicts (accepted, duplicate, conflicted, error) and
   write `output/submit-receipt.md` (including `context:` as `project` or
   `baseline`) from
   `../../../factory/templates/receipt.md`.
5. Run the gate. Rejects are not advisory: a conflicted entry needs a decision
   (`kb conflicts`, then `kb resolve`) before this stage can pass.

## Outputs

| Artifact | Location | Format |
|----------|----------|--------|
| Receipt | `output/submit-receipt.md` | `- key: value` lines |
| Verdict | `check.md` | `pass`, `fail`, or `skip` |

## Check

```bash
python3 factory/checks/stage_check.py knowledge 40_submit
```

Pass means `errors: 0`, `server_health: ok`, and accepted plus duplicate covers
every concept document in the bundle. Known server-side failure mode and the fix
are recorded in `knowledgebase/handoffs/handoff.yaml`; read it before debugging a
500.
