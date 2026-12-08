# Factory: what constrains a run

Layer 3. Material here is configured once and stays the same across runs. It is
not output: a stage reads it to learn the shape of what it must produce.

| Path | Holds | Used by |
|------|-------|---------|
| `okf/version.txt` | the one line that says which OKF version this pipeline targets | `10_distill`, `20_validate` |
| `okf/entry-contract.md` | frontmatter contract the pipeline enforces, with pointers to the canonical parser | `10_distill`, `20_validate` |
| `vocabularies/knowledge-types.md` | type → directory table, one row per allowed type | `10_distill`, `20_validate` |
| `templates/knowledge-entry.md` | copy-paste entry skeleton | `10_distill` |
| `templates/project-agent-router.md` | Layer 0 skeleton for a mounted project | `sequences/project-setup/10_scaffold` |
| `templates/distill-manifest.md` | per-run manifest of entries touched | `10_distill` |
| `templates/receipt.md` | per-run receipt for a mechanical stage | `30_index`, `40_submit` |
| `checks/stage_check.py` | runs a stage gate, writes `check.md`, exits non-zero on fail | every stage |
| `checks/doc_links.py` | resolves every file path the ICM docs name; run after editing a router or a contract | all of them |
| `checks/README.md` | how gates work, how to add one | maintainers |

## Rules for this folder

- Reference beats output. Never copy a pattern out of `knowledgebase/` or a
  stage `output/` into this folder; the docs here are the authority.
- Do not restate the OKF spec. `okf/entry-contract.md` names the fields this
  pipeline enforces and points at `tooling/central-kb/app/okf.py` for the rest.
- A check script is a gate, not a fixer. It reads, reports, and exits.
- Files here are under 200 lines. Longer means it is really a topic for `doc/`.
