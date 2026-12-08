# OKF entry contract

What this pipeline enforces on every knowledgebase entry, on top of OKF
conformance.

## Version

The target version is the single line in `version.txt` beside this file. The
bundle declares it in its root `index.md`:

```yaml
---
okf_version: "0.3"
title: <bundle display name>
description: <one sentence on the scope, and when to use it>
---
```

`20_validate` fails when the declared version differs from `version.txt`, and
warns when `title` or `description` is missing. Change the version in one place,
migrate the bundle, then re-run the gate.

## Canonical sources

| What | Where |
|------|-------|
| Normative spec, v0.3 | https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md |
| Annotated guide, per-version changelog | https://okf.md/spec/ |
| Format tour | https://okf.md/ |
| Example bundle | `samples/okf-bundle/` |
| Parser in this image | `tooling/central-kb/app/okf.py`. Written for v0.1, so the gate implements v0.3 conformance itself and does not call it |

The `GoogleCloudPlatform/knowledge-catalog` spec is a frozen v0.1 snapshot. Do not
cite it as current.

## What counts as a concept

OKF v0.3 §3.2. The gate applies these rules literally:

| File | Treatment |
|------|-----------|
| `.md`, not `index.md` or `log.md`, with frontmatter containing a non-empty `type` | concept, fully checked |
| `.md` with no frontmatter, or no `type` | not a concept, skipped with a warning. `README.md` and `AGENTS.md` can sit inside a bundle |
| `.md` with frontmatter that is not a YAML mapping, or does not parse | malformed, and an error |
| Non-`.md` file | asset, not checked |
| Any path with a dot-directory component | not part of the bundle |

## Required on every concept

`type` is the only field OKF requires. This pipeline additionally requires the
following, because the search index and the dedup step read them:

| Field | Type | Why |
|-------|------|-----|
| `type` | string | selects the directory, see `../vocabularies/knowledge-types.md` |
| `title` | string | label in `index.md` and in search output |
| `description` | string | the search snippet |
| `status` | `draft`, `stable`, `deprecated` | lifecycle. Absent means `stable`, but write it. A value outside the list is not stable, and the gate warns |
| `generated.by` | actor string | provenance |

## Optional families

`tags`, `sources`, `verified`, `stale_after`, `resource`, and for a deprecated
concept `superseded_by`. Also the Attested Computation fields in §10 of the spec.

## Actors

§7. Two forms: `<producer>/<version>` for agents and tools, `<scheme>:<id>` for
everything else.

| Scheme | Example | Trust tier it earns |
|--------|---------|---------------------|
| `human:` | `human:ahormati` | human-reviewed |
| `team:` | `team:finance-fpa` | machine-confirmed |
| `process:` | `process:finance-nightly` | machine-confirmed |
| `agent/` style producer | `agent/gemini-2.5-pro` | machine-confirmed |

Only `human:` earns human-reviewed. Use it for anything a person wrote or
confirmed. Other schemes are accepted and treated as non-human.

## Trust tiers

§5.3. A verification event is current when its `at` is at or after
`generated.at`, or when `generated` is absent. Only current events count:

- no current event: unverified
- current events from non-human actors only: machine-confirmed
- a current event from a `human:` actor: human-reviewed

When an agent rewrites a concept after a human review, the concept drops back to
unverified until a person confirms it again. Earlier events stay in the file as
history. `20_validate` warns when no verification is current.

## Timestamps

§5. Every timestamp-valued key (`generated.at`, `verified[].at`, `stale_after`,
`sources[].last_modified`, `usage_window.from`, `usage_window.to`) is RFC 3339:
a date-time with an explicit offset, or a date only, which means the start of that
day in UTC. A date-time without an offset is invalid. Quote values that look like
numbers or booleans.

## Paths

§6. One rule for links and for the fields `resource`, `sources[].resource`,
`computation`, `executor.resource`, `attester.resource` and `superseded_by`:

| Value | Resolves from |
|-------|---------------|
| `https:` or another scheme | an absolute URL |
| starts with `/` | the bundle root |
| anything else | the directory of the file that contains it |

A leading `/` is bundle-relative. It is not a host path. For a path on the host,
use a scheme: `file:///project/tooling/Dockerfile`. The gate warns when a
leading-slash value does not resolve inside the bundle, because that is almost
always a host path written the v0.2 way.

A value that resolves outside the bundle is external. A consumer must not read it
from the local filesystem.

## Extensions

§4.1. Unknown keys are allowed at every level, including inside `sources`,
`generated`, `verified`, `executor` and `attester`. Keep keys you do not
understand when you edit a file. Name your own `x-<producer>-<name>`, because no
future OKF version will define a key starting with `x-`.

## Shapes

```yaml
---
type: Decision
title: <one sentence, outcome-shaped>
description: <one line>
tags: [<topic>, <area>]
status: stable
generated: { by: agent/<model>, at: "2026-12-07T02:52:00Z" }
sources:
  - id: <short-key>
    resource: file:///project/path or https://...
    title: <label>
---
```

```yaml
---
type: Attested Computation
title: <the value being computed>
description: <one line>
status: stable
runtime: python
parameters:
  - { name: <param>, type: integer, required: true }
generated: { by: agent/<model>, at: "2026-12-07T02:52:00Z" }
---
```

`parameters` entries require `name` and `type`; `required` defaults to false. A
concept without `runtime` or without `attester` is not attestable, and a consumer
must not present it as attested.

## Body

CommonMark, with GFM tables and `[^label]` footnotes. Conventional headings:

| Heading | Use |
|---------|-----|
| `# Context` | the situation that forced the entry |
| `# Decision` / `# Pattern` | what was chosen, stated as an instruction |
| `# Consequences` | what follows, including what got worse |
| `# Computation` | a fenced sanctioned computation, one block |

State the decision, then the reason. An entry without a reason is a rumour.

## Reserved files

`index.md` and `log.md` are never concepts. A subdirectory `index.md` has no
frontmatter. The bundle-root `index.md` may carry frontmatter, and this pipeline
requires `okf_version` there plus a `title` and `description`. `log.md` has no
frontmatter.

## Check

`python3 factory/checks/stage_check.py knowledge 20_validate`
