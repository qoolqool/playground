# Stage 10: scaffold

Write the project tier so an agent that lands in `/workspace` knows where the
architecture lives.

> Paths: `/workspace` is the mounted project, `/project` is the baseline. Paths
> without a leading slash are relative to this file.

## Inputs

| Source | File / Location | Section / Scope | Why |
|--------|-----------------|-----------------|-----|
| Working (this run) | `/workspace` | top level listing | what already exists, do not clobber |
| Reference (every run) | `../../../factory/templates/project-agent-router.md` | full file | the skeleton to copy |
| Reference (every run) | `../../../CONTEXT.md` | Routing table | rows worth mirroring |
| Config | environment | `CENTRAL_KB_PROJECT` | namespace to name in the file |

## Process

1. Confirm the mount: `/workspace` and `/project` must be different directories.
   If they are the same, no project is mounted and this stage does not apply.
2. Read `/workspace/AGENTS.md` if it exists. A project that already has a router
   is edited, not replaced: keep its project-specific content and add what the
   template requires (baseline pointer, knowledge scoping, hard stops).
3. Copy the skeleton from
   `../../../factory/templates/project-agent-router.md`, then fill
   `{{PROJECT_NAME}}` and `{{PROJECT_PURPOSE}}`. The purpose is one sentence: what
   the project is and who it serves.
4. Create the project's knowledge bundle: `knowledgebase/` with `index.md` and
   the folders `decisions/ patterns/ sessions/ concepts/ references/
   computations/ handoffs/`, each holding a `.gitkeep`. Use
   `factory/templates/project-agent-router.md` for nothing here; copy the
   baseline `knowledgebase/index.md` shape instead.
5. Create `docs/` for the project's own documents. It is committed, unlike the
   bundle and the index.
6. Make sure `/workspace/.gitignore` covers `.pi/`, `.agent/`, `knowledgebase/`,
   and `dev/`. Create the file if the project has none.
7. If the project has a repeatable pipeline of its own, scaffold
   `/workspace/sequences/<name>/` with the same contract shape. Do not copy the
   baseline `factory/` or `rules/`.

## Outputs

| Artifact | Location | Format |
|----------|----------|--------|
| Project router | `/workspace/AGENTS.md` | markdown, no placeholders left |
| Knowledge bundle | `/workspace/knowledgebase/` | `index.md` plus the type folders |
| Documents | `/workspace/docs/` | committed project docs |
| Ignore rules | `/workspace/.gitignore` | `.pi/`, `.agent/`, `knowledgebase/`, `dev/` |
| Optional pipelines | `/workspace/sequences/<name>/CONTEXT.md` | same contract shape |

Never write inside `/project`. The baseline is read-only in this stage; a change
there belongs in its own commit, not in a project setup run.

## Check

```bash
python3 /project/factory/checks/stage_check.py project-setup 10_scaffold
```

Pass means: the router exists with no `{{...}}` placeholder, the knowledge
bundle has `index.md` and `decisions/`, and `.gitignore` covers the runtime
paths. `skip` means no project is mounted.
