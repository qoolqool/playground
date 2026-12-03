# Maintenance workflow

A public documentation set is a product, not a one-time export. The rules below
keep it from drifting away from the system it describes.

## Written-against revision

Every page carries a visible line immediately after the H1 and the one-line
description:

```markdown
**Status.** Verified. Written against revision `<revision>`.
```

Use a revision identifier the reader can resolve from the public material. If
the system has no public revision identifier, use an opaque build label and say
that it is opaque. Do not invent a semantic version that the system does not use.

When the system revision changes, the page is stale until it is rechecked. The
status and revision line is the staleness signal. Do not update the revision
without checking the claims.

## Claim ledger

Keep an unpublished ledger with one row per checked claim:

```markdown
| Page | Heading | Claim | How verified | Revision | Date | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| <page> | <heading> | <claim> | <command, inspection, or source> | <revision> | <date> | <role> |
```

The ledger is where the provenance lives. The page carries the status and the
revision, not the whole trail. When the revision moves, filter the ledger by the
old revision to get the recheck list.

## Docs changelog

Keep a changelog for the documentation set. One row per change:

```markdown
| Date | Page | Change | Revision | Reviewer |
| --- | --- | --- | --- | --- |
| <date> | <page> | <added, renamed, removed, re-verified> | <revision> | <role> |
```

The changelog is the release note for the docs. It tells a reader why a page
moved and which revision it now describes.

## Rename or remove a page

The rules forbid position-based references, so a rename must leave a stable
target behind. Pick one:

- **Redirect.** Keep the old path as a one-line page that links to the new path
  and says the page moved. Update the indexes and the canonical link.
- **Tombstone.** Keep the old path as a short page that says the page was
  removed, why, and where the replacement lives. Do not leave a bare 404.

Do not reuse an old anchor for a different claim. If the claim changed, give it a
new anchor and leave the old anchor pointing to the tombstone or redirect.

## Stable anchors

Cross-reference by an explicit anchor, not by a heading alone. A heading can be
reworded without anyone noticing that links point at it.

```markdown
<a id="claim-rotation"></a>
## Key rotation

See [key rotation](#claim-rotation).
```

Or, when the renderer supports it:

```markdown
## Key rotation {#claim-rotation}
```

Use a short, semantic anchor. Do not encode a position, a section number, or a
date. The anchor outlives the heading.

## Re-verification cadence

| Trigger | What to recheck | Owner |
| --- | --- | --- |
| System revision change | Pages whose ledger rows name the old revision | Module owner |
| Release candidate | Every page marked Verified, plus the front door and scope page | Docs owner |
| Quarterly, for stable reference pages | Interfaces, defaults, error shapes, reserved namespaces | Module owner |
| After an incident | The page whose claim the incident contradicted, and every page that links to it | Incident owner |
| After a rename or removal | Indexes, redirects, tombstones, inbound links | Docs owner |

Name the owner in the unpublished ledger, not on the public page. A public page
can say "the maintainer" when the reader does not need a name.

## Status values

| Status | Use when |
| --- | --- |
| Verified | A reader with the stated access can reproduce the claim against the revision |
| Designed but not verified | The design is stated, but no run or inspection confirmed it |
| Simulated | The result comes from a simulation or emulated environment |
| Deprecated | The page is retained for history and points to its replacement |

Do not leave a page status blank. A blank status is read as verified.

## Maintenance checks

1. Every page has a status and a written-against revision.
2. The ledger has a row for every claim that carries a decision.
3. The changelog has a row for every added, renamed or removed page.
4. Every renamed or removed page has a redirect or tombstone.
5. Every cross-reference uses an explicit anchor, not a heading alone.
6. The recheck list after a revision change is derived from the ledger.
