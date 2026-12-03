---
name: write-forward-design-doc
description: Write or rewrite a design document so it reads as a real design doc (requirements, proposal, decisions with alternatives, anticipated risks, acceptance criteria) instead of post-build documentation. Use whenever the user wants a design doc, design record, architecture proposal or ADR-style document produced from an implemented prototype, job spec, scripts, repo, or an existing "as-built" doc that reads like a changelog or a description of what was built. Trigger on phrases like "design doc", "doesn't look like a real design doc", "reads like post-build documentation", "rewrite the design", "not an after-the-fact doc", even if the user never says "forward" or "as-built".
---

# Write a forward-voice design doc

A real design doc is read by someone who can still disagree. It states a problem, constrains it, proposes a shape, and shows the choices and what each one costs. A post-build doc is read by someone who wants to know what exists. It describes the artifact, and the reader can only agree.

When the source material is a built prototype, the pull is to narrate the artifact. This skill reverses that: treat the built system as evidence about the design, not as the subject of the document.

## Honesty rule (read first)

Rewriting in design voice must not mean inventing a history. Never fabricate: alternatives that were "considered", meetings, a timeline, a backdated date, or intent nobody recorded.

Rationale may come only from:
1. Recorded sources: decision records, evaluation reports, earlier design docs, comments or notes in the job spec or scripts, commit messages.
2. Requirements the choice demonstrably satisfies ("satisfies R4" is a legitimate rationale).
3. Analysis you do now, labelled as analysis: "an alternative the constraints rule out is X, because ...". This is reasoning, not history.

If a decision's real reason cannot be recovered, state the requirement it serves and the cost it accepts, and ask the user in your reply instead of guessing. Keep the document's date as the real writing date, and put provenance in one header line (see Header).

## Workflow

1. **Name the design question.** One document answers one question ("how do peers join and find each other", not "everything in the deployment"). If the source holds several, propose a split.
2. **Extract from the artifacts**, into a scratch list, not the document:
   - constraints and requirements the system must meet (including ones only visible as workarounds)
   - choices made, and the nearest alternative to each (from sources or analysis)
   - numbers, and where each comes from (derived from a requirement, or a chosen parameter)
   - failure modes, and what makes each diagnosable
   - what is still genuinely undecided
3. **Sort the material** into the structure below. Anything that is only "how it is wired today" (file paths, task names, port lists, script names) goes to an Implementation reference section at the end or to a separate doc. It is not the design.
4. **Write in design voice** (rules below).
5. **Run the tell scan and the cold-reader test** (end of this file) and fix what they find.

## Structure

Keep the user's header block and section vocabulary if the repo already has one. Otherwise use:

1. **Header**: Date, Type, Status, Scope, Derived from (one line).
2. **Context and problem**: what situation forces a decision, and what breaks without one. Two to five sentences, no solution yet.
3. **Goals and non-goals**: non-goals are where scope is honest.
4. **Requirements**: numbered (R1...), each testable and each written as a need ("A stale registration must never open a gate"), never as a feature ("The gate checks a timestamp").
5. **Proposed design**: overview first (one paragraph and a diagram), then components. Each component says what it is responsible for and what it depends on. Cite requirements by ID.
6. **Decisions**: for each, the choice, at least one real alternative, and what the choice costs. A table works for the summary; give contested decisions a paragraph.
7. **Risks and failure modes**: written as anticipated, each with how it is detected and how it is contained. Residual risk gets stated.
8. **Verification plan**: acceptance criteria phrased as things to demonstrate ("a marker older than 60 seconds is rejected"). Observed results do not belong here; link to the report that holds them.
9. **Rollout and changes required**: what has to be provided for the design to exist, as an ordered list of work items or deliverables.
10. **Open questions**: only questions about the design that are truly open, each with what would settle it.
11. **Out of scope**
12. **Implementation reference** (optional, last): pointers to the job spec, scripts, plan docs. Short, link-style.

## Voice rules

- Describe the design in present tense as a proposal ("The registrar registers each service...") and obligations as "must"/"will". The system is described by what the design requires of it.
- Lead each section with the reason, then the mechanism. Never open with an artifact name.
- Replace observation with requirement: "The control plane runs as a scheduler task group" becomes "The control plane shares the deployment's lifecycle (R6), so it runs as a group in the same job."
- Present constants as parameters with a constraint: "1200-byte QUIC Initial: must fit inside the 1280-byte tunnel with headers; 1252 bytes is the known failure boundary." If the source gives no derivation, state the constraint and mark the value as chosen.
- One tense, one stance per section. Do not alternate between "will" and "was".
- Past tense is allowed in exactly one place: evidence cited from an earlier evaluation or an incident record, with a link to it.

## Header

```
# Design: <the decision, as a noun phrase>

**Date:** <real writing date>
**Type:** Design
**Status:** Proposed | Accepted | Implemented (see Implementation reference)
**Scope:** <the question this design answers, one line>
**Derived from:** <artifacts and records this was reconstructed from>
```

Status may say Implemented. That is a fact about lifecycle and belongs in the header. The body still reads as a design, and the provenance line is where the reconstruction is acknowledged. Do not add an "As-built notes" section.

## Tell scan: phrases and shapes that mark a post-build doc

Search the draft and rewrite each hit.

- Words: "as-built", "recorded after implementation", "currently", "is running", "was written after", "already", "now sits", "after the deploy", "the deployment provides".
- A section listing "Changes required" that are all already present. Reframe as ordered work items and deliverables, or fold into Rollout.
- A risks table whose rows read as incident postmortems (symptom seen, cause found). Recast as "failure modes the design must make diagnosable", keeping symptom, cause, detection and control.
- A Decisions table with no alternatives column. A decision with no alternative is a description.
- Verification criteria that report outcomes, or an empty "results" section in a design doc. Move results to the evaluation report and link.
- Identifiers as the organising principle: sections named after tasks, files or scripts rather than responsibilities.
- Open questions about operating the built system rather than about the design.
- Hedging about provenance inside the body ("no intent is attributed beyond..."). Move it to the Derived from line.

## Cold-reader test

Before finishing, check each:

1. Could a reviewer object to any decision before anything is built? If a decision reads as unchangeable fact, add the alternative and the cost.
2. Do requirements come before the design, and does every design component trace to at least one requirement?
3. Does anything in the body depend on knowing how it turned out?
4. Is every alternative either sourced or labelled as analysis?
5. Is every number either derived or marked as chosen?
6. If the implementation were deleted, would the document still tell a new team what to build and why?

If all six pass, the document is a design doc. Tell the user which items came from sources, which from analysis, and which could not be recovered and need their input.

## Output

Write the document to the file or location the user names. In your reply, list in a few lines: what moved to Implementation reference, which alternatives are sourced versus analysed, and which rationales need the user to confirm.

For a worked before/after on real material, read `references/rewrite-examples.md`.
