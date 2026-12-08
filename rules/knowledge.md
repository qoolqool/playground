# Knowledge rules

## One knowledgebase per context

- The bundle is `knowledgebase/` under the context root: the mounted project
  when one exists, otherwise the baseline. `python3 tooling/scripts/kb_paths.py`
  prints which. A project's knowledge stays in the project.
- Categories: `decisions/`, `patterns/`, `sessions/`, `concepts/`,
  `references/`, `computations/`, `handoffs/`. Write new entries into those.
- Keep one bundle per context. Do not create a second one in the same tree, and
  do not use stale copies as if they were current.
- `knowledgebase/` is gitignored runtime state and is the product of the
  pipeline. In a project it lives at `<project>/knowledgebase/`. `factory/`
  holds the schema it must satisfy.

## Entry shape

- Entries are OKF markdown with YAML frontmatter. `type` is mandatory; the
  contract the pipeline relies on is `factory/okf/entry-contract.md`.
- `type` decides the folder: `factory/vocabularies/knowledge-types.md`.
- `index.md` must list every entry. A new entry that is not in `index.md` is not
  published.

## Lifecycle

- Write through the sequence, not by hand: `sequences/knowledge/CONTEXT.md`.
  A hand-written entry skips the validation gate.
- Search before writing. A duplicate entry is a bug, not a nuance.
