# Stage 20: verify

Prove the project can reach every file it delegates to. A router that points at
a missing file is a dead end that costs a whole session.

> Paths: `/workspace` is the mounted project, `/project` is the baseline.

## Inputs

| Source | File / Location | Section / Scope | Why |
|--------|-----------------|-----------------|-----|
| Previous stage | `../10_scaffold/check.md` | line 1 | must read `pass` |
| Working (this run) | `/workspace/AGENTS.md` | full file | the delegation claims |
| Baseline | `/project/CONTEXT.md`, `/project/rules/CONTEXT.md`, `/project/sequences/knowledge/CONTEXT.md` | existence | the files a project router names |
| Baseline | `/project/factory/checks/doc_links.py` | full run | baseline link integrity |

## Process

1. Run the gate. It checks that each baseline path the project router names
   exists, that the project tier does not carry a second copy of `factory/` or
   `rules/`, and that the baseline's own doc links still resolve.
2. Read the failure lines. A missing baseline file is a baseline defect: fix it
   in `/project` and re-run. A wrong path in the project router is a stage 10
   defect: fix `/workspace/AGENTS.md` and re-run stage 10.
3. Do not weaken the gate to get past it. If a delegation is genuinely
   unavailable in this image, remove the line from the project router instead.

## Outputs

| Artifact | Location | Format |
|----------|----------|--------|
| Verdict | `check.md` | line 1 `pass`, `fail`, or `skip` |

## Check

```bash
python3 /project/factory/checks/stage_check.py project-setup 20_verify
```

Pass means every delegation resolves and the baseline is internally consistent.
`skip` means no project is mounted, so there is nothing to verify.
