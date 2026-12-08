# Context: where do I go

Layer 1. Read on entry, after `AGENTS.md`. Every row names the smallest set of
files that answers the task. Do not read further than the row needs.

## Path convention

A path in `code` is relative to the file you are reading. A path that starts
with a top-level directory (`tooling/`, `factory/`, `sequences/`, `rules/`,
`knowledgebase/`, `doc/`) is repo-relative. `<angle-bracket>` parts are
placeholders, not literal names.

## Routing

| Task | Go to | Load |
|------|-------|------|
| Start work in a newly mounted project | `sequences/project-setup/CONTEXT.md` | then `sequences/project-setup/10_scaffold/CONTEXT.md` |
| Check a project workspace is wired to the baseline | `sequences/project-setup/20_verify/CONTEXT.md` | contract |
| Any action at all | `rules/CONTEXT.md` | the one rule file that matches |
| Commit, branch, rebase, push | `rules/git.md` | full file |
| Container, compose, image, memory limit | `rules/infra.md` | full file |
| Choose or add a skill | `rules/skills.md` | full file |
| Set up or fix the private skills clone | `doc/skills-source.md` | full file |
| Write or edit a document | `rules/docs.md` | full file |
| Write a knowledgebase entry | `rules/knowledge.md` | full file |
| Save what a session learned | `sequences/knowledge/CONTEXT.md` | then `sequences/knowledge/10_distill/CONTEXT.md` |
| Check a knowledgebase entry is valid | `sequences/knowledge/20_validate/CONTEXT.md` | contract + `factory/okf/entry-contract.md` |
| Rebuild the local vector index | `sequences/knowledge/30_index/CONTEXT.md` | contract |
| Push entries to the shared KB | `sequences/knowledge/40_submit/CONTEXT.md` | contract |
| Look up what a prior session decided | the context bundle's `index.md` (`tooling/scripts/kb_paths.py kb`) | index, then one entry |
| Check where knowledge will be written | `tooling/scripts/kb_paths.py` | run it |
| Find a project's documents | `<project>/docs/` | index or the file |
| Understand the knowledge tooling | `doc/knowledge-pipeline.md` | full file |
| Debug the container or the KB | `doc/troubleshooting.md` | full file |
| Work on the tooling image | `tooling/Dockerfile`, `tooling/entrypoint-wrapper.sh` | the section you need |
| Change skill routing | `tooling/router/README.md` | full file |

## Layout contract

- `factory/` is reference. It changes rarely and constrains what you produce.
- `knowledgebase/` and `sequences/*/*/output/` are product. They change every
  run and you never learn conventions from them.
- `rules/` is binding. `sequences/` is procedural. `doc/` is explanatory.
- One fact, one home. If a rule appears in two files, the second is a pointer.

## Triggers

`status`: run `python3 factory/checks/stage_check.py --status` and report the
table. Add a sequence name to scope it to one.
`setup`: not used in this repo; the workspace is configured by the repo itself.
