# Entry skeleton

Copy, fill, delete what does not apply. Contract:
`../okf/entry-contract.md`. Folder: `../vocabularies/knowledge-types.md`.

```markdown
---
type: Decision
title: <Outcome-shaped sentence. No "considering" or "regarding".>
description: <One line. This is the search snippet.>
tags: [<topic>, <area>]
status: stable
generated: { by: agent/<model>, at: "<YYYY-MM-DDTHH:MM:SSZ>" }
sources:
  - id: <short-key>
    resource: <file:///project/path, https://..., or a bundle-relative path>
    title: <label>
---

# Context

<The situation that forced a decision. What broke, what was ambiguous, what the
constraint was. Two to five sentences.>

# Decision

<The choice, stated as an instruction to a future agent. Present tense.>

# Consequences

<What follows. Include what got worse or what is now forbidden.>

# Alternatives

<What was rejected and why, one line each. Omit only if there genuinely were
none.>
```

## After writing

1. Add the entry to `knowledgebase/index.md` under its category heading.
2. Record the path in `sequences/knowledge/10_distill/output/distill-manifest.md`.
3. Run `python3 factory/checks/stage_check.py knowledge 20_validate`.
