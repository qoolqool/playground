# Project router skeleton

The Layer 0 file for a **mounted project**. Copy to `<project>/AGENTS.md`, fill
the two placeholders, delete nothing else.

The project tier stays thin on purpose. The agent architecture lives in the
baseline at `/project`, and `pi` loads context files from the working directory
and its parents, so `/project/AGENTS.md` is never read on its own when the
working directory is `/workspace`. This file is the bridge: it names the baseline
and tells the agent to go there.

```markdown
# {{PROJECT_NAME}}: agent router

Layer 0 for this project. The agent architecture is not here; it lives in the
baseline at `/project`.

{{PROJECT_PURPOSE}}

## Where things are

| Path | Holds |
|------|-------|
| `/project/AGENTS.md` | baseline router. Read it next |
| `/project/CONTEXT.md` | task routing table for every task type |
| `/project/rules/CONTEXT.md` | git, infra, repo, skills, docs, knowledge rules |
| `/project/sequences/` | numbered stage pipelines (`knowledge`, `project-setup`) |
| `/project/agent-skills/` | private skills clone, gitignored, may be absent |
| `/project/factory/` | entry contract, type vocabulary, templates, gates |
| `/project/doc/` | baseline runbooks and design notes |
| `knowledgebase/` | this project's knowledge product and index |
| `docs/` | this project's documents |
| `.` | this project's code |

## How work flows

1. The skill router picks a skill. A skill may name a sequence under
   `/project/sequences/`.
2. Run stages in numeric order. Each stage has a contract and a gate; a stage
   that does not pass stops the sequence.
3. Reference material comes from `/project/factory/` and `/project/rules/`,
   never from an earlier stage output.

## Knowledge and docs for this project

- Entries go into `./knowledgebase/` through
  `/project/sequences/knowledge/`, not by hand. This project's knowledge stays in
  this project; the baseline keeps its own.
- `python3 /project/tooling/scripts/kb_paths.py` prints which bundle and index
  apply. In a mounted project they are `./knowledgebase/` and
  `./.agent/agentdb.sqlite3`.
- Put `{{PROJECT_NAME}}` in an entry's `tags` so a shared Central KB search can
  tell one project's knowledge from another's. Submission is scoped by
  `$CENTRAL_KB_PROJECT`, which the container sets to this project's name.
- Project documents go in `./docs/`, which is committed. Baseline runbooks are
  read-only reference in `/project/doc/`.

## Project-local work

If this project grows its own repeatable pipeline, add `./sequences/<name>/`
with the same `CONTEXT.md` contract shape as the baseline. If it grows rules the
baseline does not cover, add `./rules/<topic>.md` and point at it from here. Do
not copy `/project/factory/` or `/project/rules/` wholesale: copies drift, and
the baseline is the canonical source.

## Hard stops

- Never restart, stop, remove, recreate, or prune the `proj-*` tooling
  container, and never restart the Docker/podman machine without permission.
- Never push or force-push. Never build, push, or deploy images.
- Never commit `.pi/`, `docs/`, or `dev/`.
```

## After copying

1. Replace `{{PROJECT_NAME}}` (3 places) and `{{PROJECT_PURPOSE}}` (one line,
   what this project is and who it serves).
2. Create `knowledgebase/` (`index.md` plus the type folders) and `docs/`. Add
   `.pi/`, `.agent/`, `knowledgebase/`, and `dev/` to the project's `.gitignore`
   so runtime state cannot be committed. `docs/` stays tracked.
3. Run the gate: `python3 /project/factory/checks/stage_check.py project-setup 20_verify`

The gate fails if a placeholder survives, so step 1 is enforced, not advised.
