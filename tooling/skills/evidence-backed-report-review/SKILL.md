---
name: evidence-backed-report-review
description: Review and patch technical decision documents (whitepapers, architecture recommendations, benchmark or evaluation reports, ADRs) that rest on an evidence register, run log, or results appendix. Traces every figure and claim to its source row, catches claims that outlived withdrawn or downgraded evidence, checks grade, verdict, count and definition consistency across the documents, audits the register itself, verifies cited external papers, and returns a severity-ordered findings list plus a patch list the author can apply. Use whenever the user asks to review, audit, fact-check, tighten or patch a whitepaper, benchmark report, evaluation write-up or evidence register, attaches a report together with its evidence or results, or says things like "check the claims against the evidence", "what is still stale", "update the report after the register changed", "is this defensible", even if they never name the skill. Not for prose-only polishing of papers that have no evidence base.
---

# Evidence-backed report review

A decision document and its evidence register are one system. The sentences are rarely the problem. The problems sit in the join between the two: a claim that kept its confident wording after the run behind it was withdrawn, a finding that cites the wrong run, a count that drifted, a grade defined twice in two ways. A reader who cannot re-run the work trusts the document only as far as the join holds, so the review's job is to make every claim exactly as strong as its evidence, and to say what the decision actually rests on.

Prose polish comes last and matters least. A well-written claim that is unsupported is worse than a clumsy one that is true.

## Inputs

1. Find the document set: the report, the evidence register (or results appendix), and optionally a scenario catalogue and cited papers. Check that each attachment is actually present before relying on it.
2. If the register is missing, review internal consistency only, list which claims cannot be checked, and ask for it once. Do not guess what a run showed.
3. Read the documents' own definitions before judging them: the identifier scheme, the grade scale, the verdict vocabulary, what counts as a withdrawn claim. Apply the document's rules mechanically, and flag where the two documents define the same term differently.
4. Establish the audience and the decision. An architect who must defend a choice needs different emphasis from an engineer re-running tests.

## Workflow

Run the passes in order. Each later pass is cheaper because the earlier ones removed noise.

### Pass 1: mechanical trace

Run `scripts/trace_ids.py <report.md> <register.md>`. It reports identifiers cited but undefined, register rows never cited, finding grades that differ from the run grade, findings that cite invalid or withdrawn runs, stated counts against actual counts, verdict and grade inconsistencies in the register, and numbers in the report that appear nowhere in the register. Use `--grep` for any figure the author says was withdrawn, to find every place it is still used. Read `python scripts/trace_ids.py --help` for the identifier options if the scheme differs.

The script produces candidates, not verdicts. Confirm each against the text before reporting it. If the documents are not markdown, convert them first or do the same checks by hand.

Triage three common false positives before reporting them. A finding that cites an invalid or withdrawn run may be about that run's defect rather than supported by it. A stated count may name a track subset rather than the register total. A finding may show one grade per run before the overall finding grade. Read the finding's subject and the register row's role, not just the identifiers.

### Pass 2: claim ledger for the load-bearing sections

Take the recommendation, requirements table, decision record, conclusion and executive summary. For each claim that carries the decision, write `claim | evidence ID | what the register row says | status`. Status is supported, overstated, unsupported, or contradicted. This is where the severity-one findings come from, because these sections are what a reader acts on.

Ask of each claim: does the cited row measure this, under this condition, at this layer, with a valid instrument, and does the claim's wording match the grade? A "Met" status resting on one grade-C figure should say so in the status cell.

Check the measurement frame before the number: the start trigger, end trigger, measurement layer, and condition. A requirement about credential issue cannot be met by a run that starts at the client command. A payment-latency bound cannot be met by tunnel latency. Write the frame in the claim ledger. A frame mismatch is an S1 even when the figure itself is correct.

### Pass 3: register audit

The register is also a document under review. Check that the grade rule was applied mechanically, that every verdict matches its definition and its caveat, that headlines do not merge conditions the register itself says are not comparable, that every defect is cited by the rows it affects, and that values with ambiguous units are treated as timeouts. See `references/failure-patterns.md` for the full list.

Check that each cited row answers the finding's specific question, not just the same technology. A desk score that ranks onboarding technologies does not record a missing registry or audit path. A run that measures recovery does not establish that a path was the only path. If the row does not carry the claim, the finding is unrated or needs a new record.

### Pass 4: argument audit

Rank the reasons the decision gives. For each, ask what evidence it stands on. Keep the reason's layer and trigger the same as its evidence. A reason that says a figure "exceeds the bound" must compare the same layer, unit, and measurement frame as the bound. If a reason lost its evidence, the decision may still hold on the others, and the review should say so explicitly: that is useful news. If every reason is weak, say that instead.

Then reverse-outline the document. Write each section's one message and see which messages repeat. A caveat that appears in five sections should live in one place and be referenced from the others. Check that the conclusion does not restate a claim the body withdrew, since conclusions are usually written first and edited last.

### Pass 5: external sources

When the document cites a paper or standard for a figure, fetch the source and check the figure's scope: the population, the conditions, whether a rate is conditional on prior steps, whether the claim is about the protocol the document says it is about, and which version carries the number. Cite what the source says, in your own words, and mark what the document infers beyond it. Fetch only what the document cites; do not widen the scope.

### Pass 6: report

Use the format below. If this is a later round, start by marking each earlier item as applied, not applied, or new, and re-check the applied patches: patches introduce regressions (see failure patterns).

## Severity

- **S1, decision-affecting:** a claim in the recommendation, requirements or conclusion rests on withdrawn, invalid, mislabelled or unmeasured evidence, or contradicts the register.
- **S2, traceability:** an identifier points to the wrong record or none, a figure has no source, a crosswalk is missing.
- **S3, consistency:** counts, definitions, grades or verdicts disagree between or within documents.
- **S4, clarity:** repetition, structure, wording strength, ordering.

Lead with S1. Put S4 last and keep it short.

## Output format

1. **Status**, two or three sentences: what is resolved, what is not, and whether the decision survives. In later rounds, say which patches landed.
2. **Findings**, grouped by severity. Each finding gives the location, what the document says, what the evidence says, and the fix. Use short bullets in a table only when there are many parallel items.
3. **Decisions needed**, numbered, placed before the patches. These are facts only the author has: which condition a figure belongs to, whether two identical counts are one run, whether a missing record exists. Mark each patch that depends on one.
4. **Patch list**, register first because the report cites it, then the report. One row per change: location, exact change, dependency. Write replacement text ready to paste. See `references/patch-list-format.md`.
5. **Next step**, one sentence.

Be direct about what is and is not established. Do not soften a finding because the author worked hard, and do not inflate a minor one to look thorough.

## Principles

- **Never resolve a conflict between runs by preference.** Keep both, quote each with its condition, and say why they differ if the register knows.
- **Weaken the claim before inventing support.** If a number has no record, either the author adds the record or the claim goes. Never supply a figure from memory.
- **A change to a number touches every place it is used.** Search the whole report, including tables, prose, decision records, triggers and the conclusion.
- **A flattering defect gets the same prominence as an unflattering one.** The register should show the defects that favour the recommended option.
- **Check the direction of every ratio and the layer of every latency.** "Headroom" against a target the measurement missed is a shortfall. A path-layer figure is not comparable with a payment-layer one.
- **Estimates are labelled as estimates.** If a figure came from a caveat or a research note, the text says so.
- **Say what the reader cannot verify.** Without raw captures, a register supports internal consistency, not the original measurement. The document should say that once.
- **Quote sources sparingly and paraphrase.** The review is about the document, not the papers it cites.

## When asked to apply the patches

Edit the smallest span that fixes the issue and keep the author's voice. After editing, rerun the trace script and re-read every changed sentence against its source row. Report any new orphan figure or mismatch you introduced. Leave undecided items marked in the text as unresolved rather than guessing.

When a measurement frame is wrong, the fix is not local. Grep for the bound phrase and update the requirements row, the decision-record reason, the "why not" row and the conclusion together. When a finding changes, update its consequence cell and every table that repeats the old wording. If the repository holds a second published copy of the report, check whether it needs the same patch or is intentionally different, and say which one you patched.

## Reference files

- `references/failure-patterns.md`: the catalogue of recurring defects with how to detect and fix each. Read it during Pass 2 and Pass 3.
- `references/patch-list-format.md`: table templates, wording for replacement cells, and how to word a decision request. Read it before writing the report.
