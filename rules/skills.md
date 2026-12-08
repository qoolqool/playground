# Skill rules

## Where skills live

- Skills are **private** and live in a private repo, cloned into the checkout at
  `agent-skills/` (gitignored). Setup: `doc/skills-source.md`.
- This repo carries no skill content. `agent-skills/` is gitignored, and
  `tooling/skills/` is a drop-in point that holds only `README.md`.
- The public repo must stay clonable. Never add a submodule, remote, or URL that
  points at a private repo, and never paste private paths or hosts into a tracked
  file.
- A missing skills clone must degrade, not fail: the image builds, the container
  starts, and the agent reports what is unavailable. Keep that property when you
  touch `bootstrap.sh`, `tooling/Dockerfile`, `docker-compose.yml`, or
  `entrypoint-wrapper.sh`. None of them may fetch a submodule or mount skills.

## What a skill is for here

- The skill router is the front door. A skill describes a class of request and
  points at the sequence that carries it out. It does not hold the stage
  contracts; `sequences/<name>/` does.
- Keep a skill generic before committing it to the private repo: no
  project-specific hosts, absolute home or workspace paths, document names,
  customer data, or internal URLs. Methodology and procedure travel; local values
  do not.

## Routing changes

- A routing manifest is `routing.yaml` beside `SKILL.md` in the private clone.
  Third-party skills that cannot carry one use
  `tooling/router/routing-overrides/<name>.yaml` in this repo; keep those free of
  private detail.
- Changing routing needs a measurement, not an opinion: run
  `python3 tooling/router/eval/eval_fts5.py` and keep the frozen prompts intact.
  See `tooling/router/README.md` and `MIGRATION.md`.

## Third-party skills

- Public upstream skills (`archify`, `caveman`) are installed at image build from
  their own repos. They are not this project's skills and are not covered by the
  private-clone rule.
