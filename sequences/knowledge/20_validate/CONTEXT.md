# Stage 20: validate

Decide whether the entries this run produced, and the bundle they sit in, are
conformant. Nothing malformed gets indexed or submitted.

> Paths are relative to this file. Repo root is `../../../`.

## Inputs

| Source | File / Location | Section / Scope | Why |
|--------|-----------------|-----------------|-----|
| Previous stage | `../10_distill/output/distill-manifest.md` | `## Entries` | what this run claims to have written |
| Working (this run) | `<context>/knowledgebase/` (`kb_paths.py kb`) | every `.md` except `index.md`, `log.md` | the bundle under test |
| Reference (every run) | `../../../factory/okf/entry-contract.md` | Required, Shapes | field contract |
| Reference (every run) | `../../../factory/vocabularies/knowledge-types.md` | the table | type → folder contract |
| Canonical parser | `../../../tooling/central-kb/app/okf.py` | `validate_okf_bundle` | structural authority |

## Process

1. Run `python3 tooling/scripts/kb_paths.py` to confirm which bundle this run
   validates, then run the gate. It is the whole process for this stage: it calls
   the canonical validator, then checks the required fields and the type folder.
2. Read `output/validate-report.md`. Errors block. Warnings do not: a missing
   `title` or `description` is a quality debt, not a handoff blocker.
3. Fix errors at the source entry, never in the report. If an entry was written
   by hand outside the sequence, it still has to pass here.
4. Re-run the gate until it passes. Do not edit the validator to make an entry
   pass.

## Outputs

| Artifact | Location | Format |
|----------|----------|--------|
| Report | `output/validate-report.md` | markdown, counts plus error and warning lists |
| Verdict | `check.md` | line 1 is `pass` or `fail`, written by the gate |

## Check

```bash
python3 factory/checks/stage_check.py knowledge 20_validate
```

The gate refuses to pass when it cannot reach the validator, so a missing
submodule is a `fail` with an instruction, not a silent success. Field and folder
checks are driven by `factory/okf/entry-contract.md` and
`factory/vocabularies/knowledge-types.md`; change those files to change what
passes, and say why in the commit message.
