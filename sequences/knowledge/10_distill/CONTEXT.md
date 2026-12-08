# Stage 10: distill

Write what this session learned into the knowledgebase as OKF entries.

> Paths are relative to this file. Repo root is `../../../`.

## Inputs

| Source | File / Location | Section / Scope | Why |
|--------|-----------------|-----------------|-----|
| Working (this run) | the conversation | full | the only unique input |
| Working (this run) | the context bundle's `index.md` (see Outputs) | full file | avoid duplicates, know what exists |
| Reference (every run) | `../../../factory/okf/entry-contract.md` | Required, Actors, Shapes | frontmatter the gate enforces |
| Reference (every run) | `../../../factory/vocabularies/knowledge-types.md` | Choosing a type | picks the folder |
| Reference (every run) | `../../../factory/templates/knowledge-entry.md` | full file | body shape |
| Procedure | skill `capture-aha-moment` | full file | capture while it is fresh |
| Procedure | skill `distill-and-index` | Phase 1 only | scanning and writing steps |

Do not load `../../../doc/okf-migration.md` here. It explains a migration that
is already done; the contract above is the live shape.

## Process

1. Run the `capture-aha-moment` pass over the session. Root causes, corrections,
   and mental-model shifts found earlier go in now, not at the end.
2. Run `python3 tooling/scripts/kb_paths.py` to see which bundle you are writing
   to. Read its `index.md`. For each candidate entry, run the `search-kb` skill
   first; an entry that already exists is an edit, not a new file.
3. Write one entry per durable fact. Decisions and patterns belong in their own
   files; a session entry records what happened and points at them.
4. Put the file in the folder its `type` names, and add a line for it under the
   right heading in `knowledgebase/index.md`. Keep the bundle's `okf_version`
   equal to the single line in `factory/okf/version.txt`; `20_validate` fails on
   a mismatch.
5. Write `output/distill-manifest.md` from
   `../../../factory/templates/distill-manifest.md`, listing every path you
   wrote or edited.

## Outputs

| Artifact | Location | Format |
|----------|----------|--------|
| Entries | `<context>/knowledgebase/<namespace>/<slug>.md` | OKF markdown with frontmatter |
| Bundle index | `<context>/knowledgebase/index.md` | OKF index, one link per entry, `okf_version` from `factory/okf/version.txt` |
| Manifest | `output/distill-manifest.md` | markdown, `## Entries` list, paths relative to `<context>` |

## Check

```bash
python3 factory/checks/stage_check.py knowledge 10_distill
```

Pass means: the manifest exists, lists at least one entry, every listed path
exists, and every listed entry is linked from `knowledgebase/index.md`. A `fail`
here is almost always a forgotten index line or a forgotten manifest line.
