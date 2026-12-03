# Page templates

Use these skeletons so every page carries the same reader-facing metadata and
the same job. Replace the bracketed text. Keep the status line in the same place
on every page.

## Status and revision block

Put this immediately after the H1 and the one-line description, before the first
body section:

```markdown
**Status.** Verified. Written against revision `<revision>`.
```

Allowed status values:

| Status | Meaning |
| --- | --- |
| Verified | A reader with the stated access can reproduce the claim against that revision |
| Designed but not verified | The design is stated, but no run or inspection confirmed it |
| Simulated | The result comes from a simulation or emulated environment |
| Deprecated | The page is retained for history and points to its replacement |

Use `Designed but not verified` for a design page that has no run behind it.
Use `Simulated` when the environment is emulated, even if the mechanism is real.
Do not use `Verified` for a page that only restates a design.

## Key-points page

A sixty-second version that opens a functional section.

```markdown
# <Section> key points

**Status.** <status>. Written against revision `<revision>`.

One paragraph that says what this section answers and who it is for.

- The first point a reader must retain.
- The second point, with the condition that limits it.
- The third point, with the consequence of getting it wrong.

Read next: [<page>](<page>.md) for <what it adds>.
```

Keep it to five bullets. If a bullet needs a table, it belongs on the detail
page.

## Module guide

```markdown
# <Module>

**Status.** <status>. Written against revision `<revision>`.

What the module does, where it sits, and what it does not do.

## Responsibilities

- <Responsibility, with the boundary that limits it>
- <Responsibility, with the failure it prevents>

## Interface

| Name | Shape | Default | Notes |
| --- | --- | --- | --- |
| <field> | <type> | <default> | <constraint> |

## Configuration

| Variable | Meaning | Default | Safe range |
| --- | --- | --- | --- |
| `<name>` | <meaning> | `<default>` | <range> |

## Failure behaviour

What happens when the dependency is absent, slow, or returns an error. State the
observable symptom, not the internal exception.

## Production remark

> **Production remark.** <What a production deployment needs instead, with the
> trigger for revisiting the prototype choice.>
```

## Worked example

A walkthrough of one request or one flow, not a hands-on tutorial.

```markdown
# <Flow> worked example

**Status.** <status>. Written against revision `<revision>`.

The flow in one sentence, and the reader who benefits from following it.

## Input

The request or event that starts the flow. Use a reserved example namespace.

## Sequence

1. <Step, with the component that performs it>
2. <Step, with the state it reads or writes>
3. <Step, with the observable result>

## Output

The response, record, or state change. State what the reader can check.

## What this example does not show

The error paths, scale limits, or deployment differences that the example leaves
out. Link to the page that covers them.
```

## Reference page

For facts a reader looks up rather than reads.

```markdown
# <Subject> reference

**Status.** <status>. Written against revision `<revision>`.

What this reference covers, and the revision it describes.

## <Group>

| Name | Type | Default | Constraints |
| --- | --- | --- | --- |
| <name> | <type> | <default> | <constraint> |

## Errors

| Condition | Observable result | Recovery |
| --- | --- | --- |
| <condition> | <result> | <action> |

## Related

- [<page>](<page>.md)
```

Put the common case first. Put the exhaustive table after it. Do not make the
reader read a tutorial to find a field name.

## Decision page

A decision page is the natural home for a negative result. It says what was
chosen, what was rejected, and which evidence decided it.

```markdown
# <Decision>

**Status.** <status>. Written against revision `<revision>`.

The decision in one sentence, and the reader who must apply it.

## Context

The constraint that forces a choice. State the condition, not the preference.

## Options considered

| Option | Why it was considered | Why it was rejected or deferred |
| --- | --- | --- |
| <option> | <reason> | <evidence or condition> |

## Decision

What was chosen, and the boundary of the choice. Say what the choice does not
cover.

## Evidence

| Claim | Evidence | Grade | What it does not establish |
| --- | --- | --- | --- |
| <claim> | <run or record> | <grade> | <limit> |

## Consequences

What becomes easier, what becomes harder, and what must be monitored.

## Revisit trigger

The measurement or event that would reopen the decision. A simplification with a
trigger is a decision. Without one it is an omission.

## Production remark

> **Production remark.** <What a production deployment needs instead.>
```

## Claim ledger, unpublished

Keep this outside the published tree, for example in `.docs-review/claim-ledger.md`.

```markdown
| Page | Heading | Claim | How verified | Revision | Date | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| <page> | <heading> | <claim> | <command, inspection, or source> | <revision> | <date> | <role> |
```

The ledger is the provenance trail. The page carries only the status and the
revision. When the revision moves, the ledger tells you which pages to recheck.

## Docs changelog

Keep a changelog outside the published tree or in a clearly marked maintenance
page. One row per change:

```markdown
| Date | Page | Change | Revision | Reviewer |
| --- | --- | --- | --- | --- |
| <date> | <page> | <added, renamed, removed, re-verified> | <revision> | <role> |
```
