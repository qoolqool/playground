# Sequence: knowledge

Turns what a session learned into durable, validated knowledge, then (when
indexing is enabled) into a searchable and shared index.

The dispatcher is the `distill-and-index` skill. That skill describes the class
of request and the format; the stage contracts below are the pipeline. Nothing
here replaces the skill router, and the skill does not own the stage detail.

## Stages

| Stage | Job | Gate | Dormant |
|-------|-----|------|---------|
| `10_distill` | scan the session, write OKF entries, update the index, record the manifest | manifest entries exist and are linked from `index.md` | no |
| `20_validate` | run the canonical validator plus the field and folder contract | 0 errors | no |
| `30_index` | embed entries into the local vector DB, write a receipt | receipt counts match the bundle | yes, `DISTILL_INDEX_ENABLED=1` |
| `40_submit` | push entries to the shared Central KB, write a receipt | no rejects, every entry accounted for | yes, same flag |

## Product

`knowledgebase/` is the product, and there is exactly one per context:

| Context | Product | Index |
|---------|---------|-------|
| baseline (`/project`, no project mounted) | `/project/knowledgebase/` | `/project/.agent/agentdb.sqlite3` |
| project (`/workspace`, mounted with `--project`) | `/workspace/knowledgebase/` | `/workspace/.agent/agentdb.sqlite3` |

A project's knowledge never lands in the baseline, and the baseline's never lands
in a project. `tooling/scripts/kb_paths.py` is the only place that decides which
context applies; run it when a stage result surprises you.

```bash
python3 tooling/scripts/kb_paths.py
``` Per-run artefacts (`check.md`,
`output/*.md` receipts and manifests) are runtime state and are gitignored.

## Reference

| What | Where |
|------|-------|
| Entry contract | `../../factory/okf/entry-contract.md` |
| Type → folder table | `../../factory/vocabularies/knowledge-types.md` |
| Entry skeleton | `../../factory/templates/knowledge-entry.md` |
| Manifest skeleton | `../../factory/templates/distill-manifest.md` |
| Receipt skeleton | `../../factory/templates/receipt.md` |
| Context resolver | `../../tooling/scripts/kb_paths.py` |
| Pipeline background | `../../doc/knowledge-pipeline.md` |
| Search after writing | skill `search-kb` |

## State

```bash
python3 ../../factory/checks/stage_check.py --status knowledge
```

## Stopping

A `fail` stops the sequence. Fix the entry or the receipt and re-run the same
stage. A `skip` stops the sequence too: it means the stage was not required this
run, not that it passed. Do not resume at the next stage after a skip.
