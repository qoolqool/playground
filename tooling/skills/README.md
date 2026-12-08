# Skills

This directory is a drop-in point, not a home. No skill content belongs in this
repository: only `README.md` is tracked, and `.gitignore` enforces that.

Skills live in a private repo, cloned into this checkout at `agent-skills/`. Setup
and troubleshooting: [`doc/skills-source.md`](../../doc/skills-source.md).

## How a skill reaches the agent

1. Clone the private repo into `agent-skills/` at the repo root. That directory
   is gitignored here.
2. `entrypoint-wrapper.sh` symlinks every skill from `agent-skills/skills/` into
   `.pi/skills/`, which is where pi discovers them.
3. The router (`tooling/router/route.py`) reads every `SKILL.md` under
   `agent-skills/skills/`, plus anything left in this directory.

If the clone is missing, step 2 installs nothing and the router sees only
third-party skills. That is a supported state: the container starts and
the image builds.

## What stays in this repo

| File | Why |
|------|-----|
| `README.md` | this file; also keeps `COPY skills/` valid in the Dockerfile |
| `routing.yaml` manifests | only for skills whose intent strings are safe to publish; see `tooling/router/routing-overrides/` |

## Adding a skill

Add it to the private repo, not here. Then, if the router needs intents the skill
description does not carry, add `tooling/router/routing-overrides/<name>.yaml`
in this repo. Measure any routing change with
`python3 tooling/router/eval/eval_fts5.py` before committing.
