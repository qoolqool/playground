---
name: write-public-prototype-docs
description: >
  Write, review, and maintain anonymous, public-ready documentation for a
  prototype, where the reader has no source and no local deployment. Covers the
  site structure, page anatomy, body-versus-remark split, anonymity and style
  rules, measurement blocks, maintenance and revision status, and release
  review. Use when asked to "write the documentation", "publish the prototype
  docs", "add a module guide", "make this page public-ready", "review the docs",
  or "check this page before release".
---

# Writing public-ready prototype documentation

Documentation for a prototype that is published to people who cannot read the
source, run the system, or ask a question. Every page has to be true,
self-contained, and actionable on its own.

## When to use

Use this skill in two modes:

- **Authoring.** Start a public set, add a page or module guide, promote an
  internal note, or write a decision page.
- **Review.** Check an existing page or set before release, or after the system
  revision moved. Review mode produces findings and a patch list. It does not
  rewrite the page unless the author asks.

Do not use it for internal runbooks that legitimately name hosts, repositories or
tickets. Do not use it for prose polish alone (use `humanizer`) or for vetting an
external paper's claims (use `evidence-backed-report-review`).

## The reader, and the two tests

The reader is an integrator, an operator, or an evaluator. They are competent and
sceptical, they cannot inspect the implementation, and they will build a system
against what they read. Two tests settle almost every decision:

1. **Can they act on this?** A reader with no source access must be able to
   configure, call, operate or judge the thing from the page alone.
2. **Is it true?** A claim that has not been checked against the running system is
   a liability, because the reader cannot check it either.

Content that fails the first test because it is about your repository, incidents,
test suite or internal defects does not belong in the body. Reframe it as
guidance or a requirement, or leave it out.

## Anonymity

Treat every identifier as public.

- No organisation, product, vendor, customer or person names.
- No internal hostnames, service names, repository names, pipeline or project
  names, ticket identifiers, or file paths.
- No secrets, credentials, tokens, certificates, keys, or machine-local paths.
- No raw logs, dated dumps, or exported reports. Summarise the durable finding.
- Describe a host or component by the role it plays, not the name it has.
- Say which revision a page was written against, and state that the running
  system wins where the two disagree.
- Keep anything that is not part of the public reference out of both indexes.

### Reserved example namespaces

Use one set across the whole documentation set, and say on the front door that
the names are reserved. The full table is in [the checklist](references/checklist.md).
At minimum: the `example.com` family, `.invalid`, `.test`, TEST-NET IPv4 ranges,
`2001:db8::/32`, and angle-bracket placeholders for ports, tokens and keys. Do not
use a real public domain, a private address range as if it were an example, or a
real ticket number.

### Repo-level sweep

A clean working tree is not enough. Before release, run the anonymity sweep
against the repository, not only the published directory:

```bash
python3 <skill-dir>/scripts/anonymity_sweep.py <docs-root> \
  --deny-list <path-outside-the-tree>/deny-list.txt
```

It checks filenames, alt text, image names, PNG text chunks and EXIF, HTML and SVG
metadata, git history, historical paths, and commit author and email metadata.
Keep the deny-list outside the tree. See [the checklist](references/checklist.md).

## Self-containment and procedures

The set has to stand alone, because there is nothing else to read.

- Publish the interfaces: the machine contract, the message shapes, the error
  model, and every configuration variable, in the set itself.
- Define an abbreviation at first use, or keep a terminology page and link to it.
- Cross-reference by an explicit anchor, not by a heading alone and never by
  position. "See above" breaks the moment a page is edited.

### The runnable rule

A snippet is **runnable** when it contains any of these:

- a real host, address, repository or service name;
- a real credential, token, key or certificate;
- a complete invocation that would succeed against the system;
- a copy-paste sequence with no placeholder and no missing step.

A runnable snippet is forbidden. A **shape snippet** is allowed: a configuration
fragment, a JSON body, a SQL example, a language fragment, or a text diagram.
A shell fence is not a procedure. If a shell fence is needed, every line carries a
placeholder and the text says it is illustrative.

A procedure may be published as numbered steps with placeholders and expected
outcomes. State which parts are deliberately left out and why. Do not publish a
complete command that works.

## Site structure

- **One front door.** A page that says what the prototype is, what it does not
  prove, and where each kind of reader should start. Declare the reserved
  namespaces and the normative words here.
- **Functional sections that mirror how the system is built.** Each opens with a
  short key-points page that gives the sixty-second version before the detail.
- **Reference sections** for facts a reader looks up rather than reads: the
  interface, configuration, and a map of the modules.
- **Worked examples instead of a tutorial.** A reader who cannot install the
  system cannot follow a hands-on guide, so a walkthrough of one request or one
  flow takes its place.
- **Two indexes.** A human table of contents and a machine-readable list, both
  covering every public page.
- **One job per page**, and say which job it is: explanation, how-to, reference,
  or worked example.

## Page anatomy

1. An H1 naming the subject, in sentence case.
2. A short paragraph saying what the page is and who it is for.
3. The status and revision line. Same place on every page.
4. The body, in sections that each carry one idea.
5. Where the page describes a design, a line that separates the design from what
   a production deployment needs.
6. A closing line of related links.

```markdown
# <Subject>

One sentence that says what this page is and who it is for.

**Status.** Verified. Written against revision `<revision>`.

...
```

Use `Verified`, `Designed but not verified`, `Simulated`, or `Deprecated`. A
blank status reads as verified. See [maintenance](references/maintenance.md).

## The body and the remark

The body carries the design. The remark carries the intended design. Keeping
those roles separate is what lets a prototype be published honestly without
reading as a defect list.

- **Write the body so the thing could be rebuilt from it.** It describes what the
  system does and why, in the voice of a design.
- **Put the target in a blockquoted production remark**: what a production
  deployment needs instead. Phrase it as the solution, not as a confession.
- **Do not present an environment shortcut as the design.** A workaround adopted
  so the prototype could run is not the design just because it is what runs.
- **One home each.** Facts, figures and mechanism in the body; the requirement in
  the remark. If both carry it, delete one.
- **One remark after a passage stays inline. Two or more share one panel** as
  bullet points. Group only the remarks that qualify nothing in particular.
- **Declare the convention where the reader meets it**: once at site level, and
  on every page that carries a remark.

### Normative words

Declare the convention once on the front door: MUST is an absolute production
requirement, SHOULD is a strong expectation with a documented exception, and MAY
is a permitted option, in the RFC 2119 sense. Use the words in production remarks.
Do not use them in the body unless the body is stating a requirement. This makes
the body/remark split auditable: the body describes, the remark requires.

## Scope and security disclosure

Keep one page that states, plainly:

- what the prototype demonstrates end to end;
- what it only simulates, in a table of what it does now against what production
  would require;
- the trust anchors that are weaker than they look at first glance, each with the
  condition that should trigger revisiting it;
- how to read a measurement from the set, before the reader meets any number.

State the revisit condition, not just the simplification. A simplification with a
trigger is a decision; without one it is an omission.

A page that names a weak trust anchor is a disclosure in practice. Describe the
weakness at design level, with no exploit steps, payloads or reproduction
recipes. Say what the mitigation is and what triggers a revisit. If the weakness
is exploitable, do not publish the exploit. Give that page a separate release
review and record it in the unpublished ledger. See [the checklist](references/checklist.md).

## Presenting measurements

Every figure carries its configuration, repetitions, percentile and layer. A
single run is an observation, not a distribution. A path-layer figure is not a
payment-layer bound.

Use the fixed measurement block and the repetition rules in
[measurements](references/measurements.md). Put the block before the first figure
from a run, or beside each figure when the page mixes runs.

## Style

- **No first person.** "The system does", not "we do". The reader has no
  relationship with your team.
- Sentence-case headings, active voice, short sentences.
- No em dashes, no curly quotes.
- Name the concrete thing and state the consequence, rather than inventing
  shorthand the reader has to decode.
- State the unit on every amount and the shape of every identifier.
- Call an identifier opaque when callers must not derive it, and say what is
  guaranteed about it instead.
- Prefer a table when the reader is comparing; prefer prose when they are
  following a reason.

## Maintenance

Every page carries a status and a written-against revision. Keep an unpublished
claim ledger with one row per checked claim. Keep a docs changelog. A renamed or
removed page leaves a redirect or tombstone. Re-verify on a revision change,
before release, quarterly for stable reference pages, and after an incident.

See [maintenance](references/maintenance.md) for the revision line, ledger,
changelog, redirects, tombstones, stable anchors, cadence and owners.

## Review mode

Review mode is separate from authoring. Run the two scripts, then judge what they
cannot. Produce severity-ordered findings and a patch list. Lead with S1. Do not
rewrite the page unless the author asks.

See [review mode](references/review-mode.md) for the severity scale and output
format.

## Templates

Use the skeletons for the key-points page, module guide, worked example,
reference page, decision page, measurement block, claim ledger and changelog.
See [templates](references/templates.md).

A decision page is the natural home for a negative result: what was chosen, what
was rejected, what evidence decided it, and what would reopen it.

## Diagrams

Prefer the `archify` skill when it is available. It produces a validated
interactive HTML artifact plus light and dark PNG previews. If Archify is not
available, use a plain ASCII diagram in a fenced `text` block. Do not use a
screenshot of a viewer, a whiteboard, or a drawing tool export.

Keep one flat `archify` directory. Publish `<slug>.html`, `<slug>-light.png` and
`<slug>-dark.png`. Keep candidate JSON, receipts and review captures outside the
published tree. Embed with a linked image:

```markdown
[![Short description](archify/<slug>-light.png)](archify/<slug>.html)
```

See [diagrams](references/diagrams.md) for the type router, Archify delivery,
PNG export, ASCII fallback and verification.

## Pitfalls

- Do not publish a page that assumes a local checkout, an internal tool, or a
  colleague who can be asked.
- Do not let a snippet be runnable. A real host, a real credential, a complete
  invocation, or a copy-paste sequence with no placeholder is runnable.
- Do not leave a real name, host, path or ticket in a diagram, an example, or a
  table column. Sweep the repository history and metadata, not just the tree.
- Do not present a shortcut as the design, and do not write a remark as a defect
  report. The body is the design, the remark is the target.
- Do not let the body and a remark both carry the same requirement.
- Do not state a figure without the configuration, repetitions, percentile and
  layer behind it. Say what the claim rests on.
- Do not let a cross-reference name a heading alone or a container such as "the
  notes". Use an explicit anchor.
- Do not publish a page that is absent from the indexes, or an index entry with no
  page.
- Do not describe an interface from memory. Verify every name, shape and default
  against the system, and let the system win.
- Do not publish ASCII as a substitute for Archify when Archify is available. If
  it is unavailable, use the aligned ASCII fallback, not a screenshot.
- Do not leave candidate JSON, finalize receipts, browser-check evidence, review
  captures, logs or raw captures in the published tree.
- Do not claim a diagram was visually reviewed when only the automated browser
  check ran.
- Do not leave the status or revision blank. A blank status reads as verified.
- Do not publish a page that names a weak trust anchor without a separate
  disclosure review.

## Verification

Run the scripts, then review the judgment items.

```bash
python3 <skill-dir>/scripts/check_public_docs.py <docs-root> \
  --index SUMMARY.md --index llms.txt --require-status

python3 <skill-dir>/scripts/anonymity_sweep.py <docs-root> \
  --deny-list <path-outside-the-tree>/deny-list.txt
```

The checker covers index parity, links and anchors, style, IPs and hostnames,
shell fences, leftover artifacts, Archify PNG pairs, and status and revision
lines. The sweep covers working-tree names, alt text, image metadata, git history
and commit identities.

Then review what the scripts cannot judge: can the reader act, is every snippet a
shape or a placeholder procedure, is every interface verified against the stated
revision, does every figure carry its measurement block, does the body/remark
split hold, is every diagram legible, and does every page have a status,
revision, index entry and one job. See [the release checklist](references/checklist.md)
for the full manual list.

## Reference files

- `references/diagrams.md`: Archify, PNG export, Markdown embed, ASCII fallback.
- `references/measurements.md`: measurement block, repetitions, percentiles,
  capacity caveats.
- `references/templates.md`: page skeletons, decision page, ledger, changelog.
- `references/maintenance.md`: revision status, ledger, redirects, tombstones,
  stable anchors, re-verification cadence.
- `references/review-mode.md`: severity scale, findings, patch list.
- `references/checklist.md`: mechanical checks, manual judgment, disclosure
  review, repo-level anonymity sweep.
