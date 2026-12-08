# playground: agent router

Layer 0. Answers "where am I". Read `CONTEXT.md` next for "where do I go".

## What this is

A containerized AI-assist workspace and the shared baseline for every project
that runs in it. The repo is mounted at `/project`; a project mounted with
`bootstrap.sh --project <name>` appears at `/workspace`. One agent,
folder-based context, plain markdown.

When a project is mounted, `pi` loads that project's own `AGENTS.md`, not this
file. The project tier is a pointer back here: `factory/templates/project-agent-router.md`.

## Map

| Path | Holds |
|------|-------|
| `CONTEXT.md` | Layer 1: task routing table |
| `tooling/skills/` | drop-in point for the front door; only a README is tracked |
| `/skills` | private skills clone, mounted read-only; may be absent |
| `tooling/` | image, entrypoint, central KB, testbed, extensions, scripts |
| `sequences/` | numbered multi-stage workflows, one folder per stage |
| `factory/` | stable references: OKF contract, vocabularies, templates, checks |
| `rules/` | working rules: git, infra, repo, skills, docs, knowledge |
| `knowledgebase/` | product for this context: a project's, or the baseline's |
| `doc/` | baseline runbooks and design notes |
| `tooling/scripts/kb_paths.py` | prints which bundle and index apply |
| `dev/` | scratch workspace (gitignored) |

## How a request flows

1. The skill router picks a skill. That dispatch is unchanged and stays on top.
2. If the skill names a sequence, open `sequences/<sequence>/CONTEXT.md`.
3. Run stages in numeric order. Each stage has a contract and a check; a stage
   that fails its check stops the sequence.
4. Constraints come from `factory/` and `rules/`. Never copy patterns from an
   earlier stage output.

## Read before acting

- Rules that bind any action: `rules/CONTEXT.md`
- Knowledge pipeline: `sequences/knowledge/CONTEXT.md`
- Familiar symptom: `doc/troubleshooting.md`

## Hard stops

- Work inside this checkout. Do not read other host checkouts unless named.
- Never restart, stop, remove, recreate, or prune the `playground-tooling` tooling
  container, and never restart the Docker/podman machine without permission.
- Never push or force-push. Never build, push, or deploy images.
- Never commit `.pi/`, `knowledgebase/`, `docs/`, or `dev/`; they are runtime state.
- `knowledgebase/` is written only through the knowledge sequence, never by hand.
- A project's knowledge and documents stay in that project, never in `/project`.
