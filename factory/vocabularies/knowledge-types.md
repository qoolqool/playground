# Knowledge types

One row per type this pipeline accepts. `20_validate` fails an entry whose folder
does not match its `type`, so this table is a checked constraint, not a note.

| Type | Directory | Present | Use for |
|------|-----------|---------|---------|
| `Decision` | `decisions/` | yes | a choice with alternatives that were rejected |
| `Pattern` | `patterns/` | yes | a repeatable way to do something, including troubleshooting procedures |
| `Session` | `sessions/` | yes | what one working session did and what changed |
| `Concept` | `concepts/` | yes | a durable idea or definition the project uses |
| `Reference` | `references/` | yes | a pointer to an external or internal source worth keeping |
| `Attested Computation` | `computations/` | yes | a sanctioned way to compute a value, with a receipt |
| `Handoff` | `handoffs/` | yes | state handed to the next session (see `knowledgebase/handoffs/handoff.yaml`) |

## Choosing a type

- Ask what a future agent would search for. If it searches for "why did we pick
  X", it is a `Decision`. If it searches for "how do we do X here", it is a
  `Pattern`.
- `Session` is the only type whose value decays. Every durable fact inside a
  session entry belongs in its own `Decision` or `Pattern` entry.
- Do not invent a type. An unknown type lands in a lowercased folder and will
  fail `20_validate`; add a row here and in `knowledgebase/` first.

## Reserved files

`index.md` and `log.md` are bundle files, not types. `knowledgebase/handoffs/handoff.yaml` is
session state, not an OKF concept document, and is exempt from this table.
