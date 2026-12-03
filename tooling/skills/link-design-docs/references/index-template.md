# Design index template

Use as `README.md` in the design directory. The checker verifies that every doc is linked here and every link resolves; the coverage matrix is maintained by judgment.

```markdown
# Design index

**Updated:** <date>
**Inventory sources:** <job spec path, decision records path, evaluation reports, flags files>
**Inventory limits:** <what could not be read or was not found>

## Reading order

1. [<Doc A>](<file>.md): <the question it answers>. Read first; others assume it.
2. [<Doc B>](<file>.md): <question>. Needs A.
3. [<Doc C>](<file>.md): <question>. Needs A and B.

## Dependency map

A to B means A depends on B.

- <Doc C> to <Doc B>, <Doc A>
- <Doc B> to <Doc A>

## Coverage matrix

| # | Design area | Source in the system | Doc | Coverage | Note |
| --- | --- | --- | --- | --- | --- |
| 1 | <area> | <file / record / flag> | [<doc>](<file>.md) | Covered | |
| 2 | <area> | <source> | [<doc>](<file>.md) | Partial | Mentioned in section X, no requirement or decision |
| 3 | <area> | <source> | none | Uncovered | Stub G1 |
| 4 | <area> | <source> | n/a | Not design | Operational procedure only |

Coverage values: Covered, Partial, Uncovered, Not design.

## Orphans and overlaps

- <Doc> maps to no inventory item. Plan, or stale?
- <Doc X> and <Doc Y> both describe <mechanism>. Owner: <which doc>, other links to it.

## Gaps

Stub list, one per Partial or Uncovered row. See SKILL.md for the stub format.

## Superseded

| Doc | Superseded by | Date |
| --- | --- | --- |
```

## Notes on use

- Number rows; stubs and reports refer to them.
- Keep the matrix to areas where a decision or constraint exists. "Not design" rows exist so operational material is accounted for rather than silently dropped.
- When a doc is added, the checker fails until the index lists it. That is the point.
