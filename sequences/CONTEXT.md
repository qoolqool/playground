# Sequences: multi-stage workflows

Layer 2 lives here. A sequence is a numbered pipeline where stage N's output is
stage N+1's input. The numbering is the execution order; the files are the state.

| Sequence | Stages | Fronted by skill | Product |
|----------|--------|------------------|---------|
| `knowledge/` | 10 distill → 20 validate → 30 index → 40 submit | `distill-and-index` | `knowledgebase/` |
| `project-setup/` | 10 scaffold → 20 verify | none, it is a setup run | `/workspace/AGENTS.md` (the mounted project) |

## How to run one

1. Read `<sequence>/CONTEXT.md`. It names the order, the dispatcher, and where
   the product goes.
2. Open the first stage whose `check.md` is not `pass`.
3. Follow that stage's `CONTEXT.md` contract. Load only what its Inputs table
   names.
4. Run its check. `fail` or `skip` means stop; do not hand off.
5. Hand off to the next stage only on `pass`.

## Rules
- A stage folder holds `CONTEXT.md`, `output/`, and whatever the check wrote.
  Nothing else. If a stage needs reference material, it lives in
  `../factory/` or `../doc/`, and the contract points at it.
- One stage, one job. If a contract needs "and also", it is two stages.
- Never read a previous run's output to learn a pattern. Read
  `../factory/` for the pattern; read `output/` for this run's material.
- Adding a sequence means adding a folder, a `CONTEXT.md`, stage folders with
  `CONTEXT.md`, and gates in `../factory/checks/stage_check.py`.
