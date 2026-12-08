# Distill manifest skeleton

The per-run record of what `10_distill` touched. It is the scoped input for
`20_validate`, and it is what lets the gate tell "this run wrote nothing" apart
from "this run forgot to record what it wrote".

Path: `sequences/knowledge/10_distill/output/distill-manifest.md`

```markdown
# Distill manifest

- at: <YYYY-MM-DDTHH:MM:SSZ>
- session: <short-slug-for-this-session>
- actor: agent/<model>

## Entries

- knowledgebase/decisions/<slug>.md
- knowledgebase/patterns/<slug>.md

## Skipped

- <thing you considered and dropped, one line, with the reason>
```

Rules:

- Paths are relative to the context root and start with `knowledgebase/`. The
  context root is the project when one is mounted, otherwise the baseline. See
  `../../tooling/scripts/kb_paths.py`.
- One path per line, prefixed `- `.
- The `## Entries` heading is required, even when the list is empty.
- An entry listed here must already exist on disk and be linked from
  `knowledgebase/index.md`. The gate enforces both.
