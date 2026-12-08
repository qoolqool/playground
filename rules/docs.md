# Document rules

Applies to any guide, how-to, report, onboarding note, proposal, or design note,
whether it is published or only shared.

## Voice

- Apply the `humanizer` skill before finalizing. Remove inflated wording, em-dash
  overuse, rule-of-three lists, passive voice, and filler so the text reads
  natural. Do not skip this for anything published or shared.

## Diagrams

- When a document contains ASCII or box-drawing diagrams, also apply the
  `humanizer` skill's ASCII Diagram Repair section: align every line in a
  `text`/`ascii` block to equal width, use spaces rather than tabs, keep
  box-drawing glyphs (─ ┌ ┐ └ ┘ ├ ┤ ┼) aligned across rows, and re-check arrow
  alignment after any edit.

## Where documents live

| Document | Home | Tracked |
|----------|------|---------|
| Project guide, report, design note | `<project>/docs/` | yes |
| Project SDLC design and implementation records | `<project>/docs/sdlc/` | yes |
| Baseline tooling runbook (this repo) | `doc/` | yes |
| Session scratch or generated artefact | `dev/` | no |

A project's documents belong to the project. Do not write project documents into
`/project`: the baseline keeps only what is true of the tooling itself.
`/project/docs/sdlc/` is legacy output from before this rule; do not add to it.

## Runbooks

- When a symptom matches a runbook or procedure under `doc/`, follow it instead
  of improvising a sequence of commands. `docs/` in the baseline is generated
  SDLC output, not a runbook home.

## Structure

- A document answers a question. Put the answer first, then the detail.
- Every number and claim should trace to a file, a command, or a run. If it
  does not, say so instead of asserting it.
