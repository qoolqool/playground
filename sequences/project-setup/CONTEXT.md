# Sequence: project setup

Bring a new mounted project up to the point where an agent can work in it
without being told anything. One baseline, many projects: this sequence touches
`/workspace` (the project) and reads `/project` (the baseline) without changing
it.

It runs **inside** the container, after `bootstrap.sh --project <name>` has
mounted the project. Registration in `projects.yml` and the container start
happen on the host and are not staged here, because a gate inside the container
cannot verify a host path.

## Stages

| Stage | Job | Gate |
|-------|-----|------|
| `10_scaffold` | write the project tier: `AGENTS.md` from the template, `.gitignore`, optional `sequences/` | the file exists, has no placeholders, and names the baseline |
| `20_verify` | prove the project can reach everything it delegates to | delegations resolve and the baseline doc links pass |

## Preconditions

| Condition | How to check |
|-----------|--------------|
| Project registered on the host | a `<name>: <path>` row in `projects.yml` |
| Container started with `--project <name>` | `/workspace` and `/project` are different directories |
| `$CENTRAL_KB_PROJECT` set to the project name | `echo $CENTRAL_KB_PROJECT` |

If `/workspace` and `/project` are the same directory, no project is mounted and
both gates return `skip`.

## Product

Everything the project owns lives in the project: `/workspace/AGENTS.md`,
`/workspace/knowledgebase/` (the project's knowledge product and index),
`/workspace/docs/` (the project's documents), and optionally
`/workspace/sequences/`, `/workspace/rules/`, `/workspace/dev/`.

Nothing project-specific is written into `/project`. Check with
`python3 /project/tooling/scripts/kb_paths.py`.

## Reference

| What | Where |
|------|-------|
| Project router skeleton | `../../factory/templates/project-agent-router.md` |
| Task routing table | `../../CONTEXT.md` |
| Working rules | `../../rules/CONTEXT.md` |
| Knowledge sequence | `../knowledge/CONTEXT.md` |

## State

```bash
python3 ../../factory/checks/stage_check.py --status project-setup
```
