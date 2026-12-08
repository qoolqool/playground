# Repo rules

## Stay in scope

- Work inside `/project` (`/workspace`). Do not read other checkouts on the host
  unless the user names them in this session.
- Take committed facts from the repo in front of you, not from memory of another
  project.

## Where files belong

- The repo is the committed source of truth.
- Dev and runtime artifacts (compose overrides, local job specs, generated
  configs, tool output) do not belong in git; keep them in a dev workspace
  outside the repo, for example `/workspace/dev`.
- A container that talks to the host daemon needs the daemon-visible host path,
  not a container-local one.
- Layer rules: `factory/` is reference, `knowledgebase/` and
  `sequences/*/*/output/` are product, `rules/` binds, `doc/` explains.
- `.pi/`, `knowledgebase/`, `docs/`, and `dev/` are gitignored runtime state. Do
  not force-add them.
