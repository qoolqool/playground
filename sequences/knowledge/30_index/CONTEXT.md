# Stage 30: index

Embed the validated bundle into the local vector index so `search-kb` can find
it. Dormant unless `DISTILL_INDEX_ENABLED=1`.

> Paths are relative to this file. Repo root is `../../../`.

## Inputs

| Source | File / Location | Section / Scope | Why |
|--------|-----------------|-----------------|-----|
| Previous stage | `../20_validate/check.md` | line 1 | must read `pass` |
| Working (this run) | `<context>/knowledgebase/` (`kb_paths.py kb`) | every `.md` except reserved | what gets embedded |
| Reference (every run) | `../../../factory/templates/receipt.md` | `30_index` keys | receipt shape the gate reads |
| Tool | `../../../tooling/scripts/load-kb-to-memory.py` | full run | the indexer; resolves the context itself |
| Tool | `../../../tooling/scripts/kb_paths.py` | full run | prints bundle and index paths |
| Config | environment | `DISTILL_INDEX_ENABLED` | enables this stage at all |

## Process

1. Confirm `../20_validate/check.md` says `pass`. If it does not, stop here.
2. Confirm `DISTILL_INDEX_ENABLED=1`. If it is not set, the gate returns `skip`
   and the sequence stops. That is the current default and not an error.
3. Run the indexer:

   ```bash
   python3 tooling/scripts/load-kb-to-memory.py
   ```

4. Read its output for the namespace counts and the model it used. Write
   `output/index-receipt.md` from `../../../factory/templates/receipt.md`.
   `entries_in_bundle` is the count of concept documents in the bundle;
   `entries_in_index` is what the indexer reported storing. Set `context:` to
   `project` or `baseline`; the gate refuses a receipt that does not say.
5. Run the gate. A count mismatch means the indexer dropped entries. Re-run it
   once; if the mismatch persists, record it in `output/` and stop.

## Outputs

| Artifact | Location | Format |
|----------|----------|--------|
| Receipt | `output/index-receipt.md` | `- key: value` lines |
| Verdict | `check.md` | `pass`, `fail`, or `skip` |
| Index | `<context>/.agent/agentdb.sqlite3` | SQLite, runtime, not source |

The vector DB is not evidence. The receipt is.

## Check

```bash
python3 factory/checks/stage_check.py knowledge 30_index
```

`skip` means the stage is disabled by configuration and authorises nothing
downstream. `fail` means the receipt is missing, incomplete, or inconsistent with
the bundle.
