# Diagrams

A diagram is part of the page. It carries a relationship or a sequence the prose
cannot make obvious, and it follows the same anonymity, evidence and style rules
as the text.

## Choose the tool

Prefer the `archify` skill when it is installed and the CLI runs. Check with
`command -v archify` or the Archify skill path before authoring. It produces a
validated interactive HTML artifact plus light and dark PNG previews. If Archify
is unavailable, use a plain ASCII diagram in a fenced `text` block and record in
the work notes that the fallback was used. Do not use a screenshot of a viewer, a
whiteboard, or a drawing tool export.

| The reader's question | Archify type |
| --- | --- |
| What exists, who owns it, and how is it connected? | `architecture` |
| What happens in what order, with which gates? | `workflow` |
| Which calls cross which boundary, and what returns? | `sequence` |
| Where does data or money go? | `dataflow` |
| What state is it in, and what moves it? | `lifecycle` |
| Which tables exist, with which keys? | `erd` |
| Which types relate, and how? | `class` |
| What contains what? | `tree` |
| When did it happen? | `timeline` |
| Where did the time go? | `waterfall` |

Read the Archify skill before authoring. One diagram answers one question. If a
second question needs a second diagram, give it its own artifact and its own
slug rather than crowding the first.

## Where the files live

Keep one flat `archify` directory at the root of the documentation set. Never
place a diagram beside its page and never nest a diagram folder inside another.

| File | Purpose | Published |
| --- | --- | --- |
| `<slug>.html` | Interactive artifact with theme and motion | Yes |
| `<slug>-light.png` | Markdown preview for a light page | Yes |
| `<slug>-dark.png` | Markdown preview for a dark page | Yes |
| `candidate.json`, receipts, review captures | Authoring and verification evidence | No; keep them under `.archify` outside the published tree |

Name the slug after the page subject, not the page number. A reader who opens
the folder should be able to tell which diagram belongs to which page. Diagrams
are artifacts, not pages; do not add them to the human or machine index.

## Author and deliver with Archify

Set `meta.output` to `archify/<slug>.html`, set `meta.quality_profile` to
`showcase`, and keep the title in sentence case. Author the complete candidate,
then run `finalize` once. A passing receipt covers validation, delivery, the
strict artifact check, and the real-browser check.

Repair only on a non-zero exit or a reported layout recommendation. When the
recommendation is positional, change node positions and sizes only and leave
every node, edge, label and source as it was. Rerun the complete `finalize` with
its own `--out-dir` when the previous artifact already owns browser evidence.

Use the delivered HTML as the source of truth. Do not hand-edit the HTML or the
SVG, and do not compose a diagram from a screenshot of the viewer.

## Export PNG for Markdown

Run the helper from the documentation set's root:

```bash
python3 <skill-dir>/scripts/export_archify_png.py archify/<slug>.html --out-dir archify
```

This is an authoring command for the agent, not content for a published page.

The helper reads the delivered HTML, extracts the inline SVG and the styles that
theme it, wraps the SVG in a minimal page, and renders it in headless Chromium at
2x with motion disabled. It writes `<slug>-light.png` and `<slug>-dark.png` on the
theme background, with a small margin, and it fails if the PNG dimensions do not
match the requested size. It contains the diagram only: no viewer header,
toolbar, cards, or motion state.

- Keep the 2x scale. A 1000x600 viewBox becomes a 2000x1200 PNG, which survives
  print and high-density displays.
- Both themes are exported because the PNG has an opaque background. Embed the
  one that matches the page, and keep the other for a themed renderer.
- Pass `--chromium PATH` or set `CHROMIUM_BIN` when Chromium is not on the path.
  Use `--scale`, `--pad`, `--slug`, or `--keep-work` only when the defaults do not
  fit the page.
- The helper can prove the image is the right size. It cannot judge whether the
  diagram is complete or its labels are legible. Inspect the PNG when the diagram
  changed, and say whether that inspection happened.

## Embed in Markdown

Use a linked image, not a bare image and not a renderer-specific embed:

```markdown
[![Short description](archify/<slug>-light.png)](archify/<slug>.html)
```

Follow it with one sentence that says what the diagram shows, and, when useful, a
link line that names the interactive version. Do not repeat the diagram's card
content in the caption. Refer to the diagram by its heading in prose, never as
"the image above".

Keep the alt text short and descriptive. It is the only version a reader without
images receives. If the diagram carries a figure, name its configuration in the
surrounding text or leave the number to the measurements page.

## ASCII fallback

Use ASCII only when Archify is unavailable. The fallback is still a diagram, not
a sketch.

- Put it in a fenced `text` block. Use spaces, not tabs.
- Use `+`, `-`, `|` and `>` for boxes and arrows. Keep every line the same width
  inside the block. Do not use box-drawing glyphs unless the whole block is
  aligned on a monospace grid.
- One diagram answers one question. Do not combine topology, sequence and
  measurements in one block.
- Label the configuration when the diagram carries a figure.
- Keep role labels and reserved example names. No real host, person, customer,
  path or ticket.
- Do not paste a terminal screenshot or a rendered HTML page as a diagram.
- If the ASCII block needs more than about 40 lines, split it or explain the
  relationship in prose instead.

## Diagram content

- Follow the anonymity rules: role labels, reserved example namespaces, and no
  real hostnames, credentials, customer names or internal paths.
- Every node and edge must be traceable to a sentence in the page or to the
  system. Do not draw a topology the text does not support.
- Do not let a diagram replace a required explanation. The body must still say
  what the diagram shows and why it matters.
- A diagram that carries a measurement is a measurement. Name its configuration
  or omit the number.
- Do not claim a diagram was visually reviewed when only the automated browser
  check ran.

## Verify diagrams

1. Every Archify HTML has `<slug>-light.png` and `<slug>-dark.png`.
2. The embedded PNG links to the HTML, and the alt text is non-empty.
3. The PNG came from the delivered HTML, not from a viewer capture.
4. No candidate JSON, receipt or review capture is in the published tree.
5. The diagram is still legible at the width it will be rendered.
6. An ASCII fallback has equal-width lines and no unaligned box-drawing glyphs.
