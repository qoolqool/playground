# Failure patterns in evidence-backed reports

Each entry gives the symptom, how to detect it, and the usual fix. The order follows how often the pattern decides whether a recommendation is defensible, not how easy it is to spot.

## Contents

1. Claims that outlive their evidence
2. Mislabelled or mismatched evidence
3. Comparison errors
4. Grade and verdict errors
5. Number and unit errors
6. Source-scope errors
7. Consistency drift
8. Structure and wording
9. Regressions introduced by patches

---

## 1. Claims that outlive their evidence

**Withdrawn claim still used.** The register withdraws a figure, verdict or comparison, but the report keeps using it in a table cell, a "what held" paragraph, a decision rationale, or the conclusion.
Detect: take every withdrawn, invalid or not-exercised row and every disagreement marked withdrawn; search the report for the figure, the run ID, and the phrase that described the claim. Check the conclusion and executive summary last, because they are written first and edited last.
Fix: replace the figure with the corrected condition or remove it. If a decision reason loses its evidence, mark it as unmeasured and say which other reasons carry the decision.

**Requirement marked "Met" on weak evidence.** A requirements table says Met where the observed cell is a single grade-C figure, a figure from a harness-bound run, or a figure measured on the wrong path.
Detect: for each Met status, read the grade and verdict of every cited run and ask whether the cited figure measures the thing the bound is about.
Fix: state the basis in the status cell ("Met on one grade-C figure, margin about X") or change the status to Not established.

**Requirement frame differs from the run frame.** The bound starts at credential issue, the run starts at the client command. The bound is end-to-end payment latency, the run measures tunnel latency. The bound is a path change, the run measures payment success. The figure is correct and still answers a different question.
Detect: put the bound's start, end, layer and condition beside the run's Question and Condition. Do this for every Met or Partial status.
Fix: name the measured leg in the observed and status cells, and mark the unmeasured leg. Do not use a tunnel or path figure to mark a payment bound as Met.

**Conclusion restates a retired argument.** The body corrects a claim, the conclusion repeats its original wording.
Fix: read the conclusion against the corrected body, sentence by sentence.

## 2. Mislabelled or mismatched evidence

**Run label disagrees with the path actually used.** A cell labelled relay used a direct path, a cell labelled baseline had impairment on, a run labelled "all symmetric" had one stable gateway.
Detect: read the defect list for label failures, then check every figure that came from the affected cell, including figures quoted in other rows' caveats.
Fix: attribute the figure to the path it actually measured, and withdraw any derived quantity such as an overhead.

**Wrong run cited.** The identifier resolves, but the run answers a different question. A finding about relay loss cites a run about signature blocking. A finding about a missing command cites a run about network latency.
Detect: for every finding, read the register row's Question column and compare it with the finding's mechanism, not just its topic. Pay particular attention to rows with similar numbers.
Fix: cite the run that carries the evidence, or add a register row if none does.

**Subject-run citation flagged as support.** The trace script flags a finding that cites an Invalid or Withdrawn run. Sometimes the finding is about that run's defect, so the citation is the subject, not support.
Detect: read the finding's failure and consequence. If the finding says the run was withdrawn, invalid, or not reproduced, the run is the subject. If the finding uses the run to prove a separate behaviour, the citation is support and must be fixed.
Fix: keep the citation but state the status in the cell ("L-10 (C, withdrawn)") or replace the support with a valid row. Do not mark the finding as supported by an invalid run.

**Desk row cited for a claim it does not record.** A ranking or score row is cited for a specific gap the row never states. The row answers a different question, even though it covers the same technology.
Detect: read the desk row's question, headline and caveat. If the claim is absent, the row is not evidence for it.
Fix: cite the desk row that records the claim, add one, or mark the finding "No run (D)" or unrated.

**Invalid repeat used as non-reproduction.** A first run fails, the repeat is Invalid, and the report says the failure "was not reproduced." An invalid repeat cannot establish non-reproduction.
Detect: for every "not reproduced", "did not recur" or "contradicts" claim, read the repeat's verdict.
Fix: say "the repeat was invalid, so the outage is unconfirmed." Keep the mechanism that both runs did confirm, and remove the non-reproduction claim.

**Orphan figure.** A number in the report appears nowhere in the register: counts like "3 of 33", ranges, per-condition values.
Detect: the trace script's candidate list, then confirm by reading.
Fix: add the record, or delete the figure, or label it with its real source ("research note, no run record").

**Evidence type wrong.** A finding with no register record is tagged desk (D) when it is a lab observation, or a desk finding cites a run for a different technology.
Fix: use a distinct marker for "unrated, no record" and cite the desk row that actually covers the technology.

**Duplicate numbers across scenarios.** The same count appears in two different scenarios (for example 7 of 39 in both a symmetric-NAT run and a full-outage run).
Detect: list repeated "N of M" pairs.
Fix: ask the author whether they are separate runs; if so, say so in both caveats.

## 3. Comparison errors

**Across layers.** Path-layer timing compared with payment-layer timing, process-start compared with credential-issue, or a tunnel-latency figure compared with an end-to-end payment bound.
Detect: read the bound cell and the observed cell separately. If one says "end to end", "payment", "credential issue" or "path change" and the other does not, the comparison is across frames.
Fix: only compare like with like. If the bound was not measured at its own layer, mark it Not established and quote the figure with its real layer.

**Across campaigns or conditions.** One range spans two campaigns, block types, restart methods or cache states that the register says are not comparable.
Detect: look for ranges in register headlines and for "to" in requirement cells.
Fix: list each condition's figure separately and name the condition.

**Direction of a ratio.** "N times headroom" where the measured value is below the target.
Detect: for every ratio, compute it and ask which side is larger.
Fix: call it a shortfall, or compare capacity to the configured limit and say it was not measured.

**Latency claims without a valid relay-only measurement.** An overhead computed from a pair of cells where one cell's label is invalid.
Fix: withdraw the overhead, and if another run holds the only valid relay-only figure, surface it prominently instead of leaving it in a table cell.

## 4. Grade and verdict errors

**Grade rule applied unevenly.** The register defines which conditions earn the top grade, but some rows with those conditions carry a lower one and some without carry the top.
Detect: list each row's condition next to the rule's trigger list and mark mismatches.
Fix: apply the rule mechanically, or add one sentence to the rule explaining the exceptions ("grade follows the primary condition under test").

**Verdict contradicts definition or caveat.** Pass on a run with a harness defect, a pass on 0 of 5 trials, a pass with an integration-cost headline that lists five failures.
Detect: read verdict, headline and caveat together. Check the verdict against the definitions table.
Fix: change the verdict, using the closed vocabulary. Instrument failures are Invalid. Faults that never reached the condition are Not exercised.

**Finding grade differs from run grade.** The finding's grade is the author's, but one that is better than the worst cited run needs a reason.
Fix: align them or explain the difference where the grade is defined.

**Per-run grades shown as the finding grade.** A finding cites two runs with different grades and lists them in run order, so the first grade looks like the finding's grade. The finding is only as strong as the weakest cited run.
Detect: compare the evidence cell with the table's grade rule. If the cell says "W-11 (A), W-17 (C)" the finding is C, not A.
Fix: state the finding grade after the run grades, or use one grade for the finding and put per-run detail in the caveat.

**Grade and verdict disagree.** Withdrawn, Invalid or Not exercised verdicts should carry the limited-evidence grade, and desk rows should be Not run with the desk grade.

## 5. Number and unit errors

**Unit-ambiguous outliers.** A value that would be hours if milliseconds and seconds if microseconds, in a record that also shows corruption.
Fix: record it as a timeout, not a measurement. Do not choose a unit.

**Derived figures with no derivation.** Headroom multiples, percentages and ratios appear without the quantities they came from.
Fix: state numerator and denominator once.

**Counts that drifted.** Stated counts of runs, tracks, defects and disagreements no longer match the register after rows were added, moved or renumbered.
Detect: the trace script's count section.

**Aggregate count mistaken for register total.** "The overlay has 18 run records" is a track subset, not a claim that the register holds 18. The trace script compares it with the total and reports a mismatch.
Detect: read the noun after the number. "The overlay has", "the peer-to-peer track has", "the browser track has" are subsets.
Fix: qualify the count as a subset, or compare it with the track total rather than the register total.

## 6. Source-scope errors

**Conditional rate quoted as unconditional.** A published success rate that holds given earlier steps succeeded is quoted as an overall rate.
**Population transplanted.** A field measurement across real networks is quoted as a figure for a specific topology such as symmetric NAT.
**Protocol swapped.** A measurement about one protocol is used as evidence about a related one.
**Version drift.** A headline number appears in a later version of the paper but not the version cited.
Detect: fetch the source, read the abstract and method for the conditions, and compare with the sentence that cites it.
Fix: restate the figure with its conditions, cite the version that contains it, and mark anything the document infers beyond the source.

## 7. Consistency drift

**Definition drift between documents.** The report and the register define the same grade or term differently, or each says the other is authoritative.
Fix: one document owns the definition and the other points to it, or the text is identical.

**Identifier drift.** Rows renumbered or moved (a desk row that used to carry a run prefix), scenario IDs used in prose with no crosswalk, ordering that looks accidental.
Fix: add a crosswalk, keep IDs stable, sort the table.

**Terms defined only by acronym or product name.** A glossary that introduces a product-specific term in a document that claims to hold no vendor identities.
Fix: use the neutral term.

## 8. Structure and wording

**Verb strength.** "Shows" where the evidence is directional, "fails" where it failed once and the repeat was invalid, "protocol property" where the cause is unresolved.
Fix: match the verb to the grade and the reproduction status. A grade-C comparison suggests or is consistent with a mechanism. It does not show it.

**Estimate presented as measurement.** A build estimate, a research-note projection or a planning range appears in a consequence cell beside measured figures, with no "estimated" label.
Detect: scan consequences and decision rationales for round ranges and "months", "weeks", "days" or "times" that do not resolve to a register row.
Fix: label the figure as an estimate and name the assessment it came from.

**Boundary contradiction after a design change.** One section says the relay changes with the transport, another says the transport takes over without changing the relay. Both cannot be true.
Detect: search for "without changing", "drop-in", "same relay" and "different relay" after any transport or component swap is described.
Fix: name the boundary precisely. Say which component changes and which plane, policy or record keeps its role.

**The same caveat in five sections.** Caveats added during patching accumulate.
Fix: reverse-outline. Keep the full statement in one section and reference it elsewhere.

**One figure carrying a decision.** The only valid measurement of a quantity that the recommendation depends on sits in a table cell.
Fix: lift it into the unmeasured list and the production remarks, and say a second measurement is needed.

**Reasons that no longer support the conclusion.** After a reason is withdrawn, the list of reasons still reads as if it had its original count and force.
Fix: reduce the list, renumber, and make sure the intro to the list matches.

## 9. Regressions introduced by patches

Patches are written quickly and often introduce new errors. After each patch round, check:

- A replacement sentence that describes a comparison using labels the register has since corrected (for example, calling a path "relayed" when the register labels it direct).
- A new figure in the report with no register row.
- A grade or verdict changed in one document and not the other.
- A count that changed because a row was added.
- A newly added caveat that contradicts a neighbouring row's headline.
- A defect referenced by the report (for example "eleven defects") that the register does not contain.
- A finding retitled to match the evidence while its consequence cell still carries the stronger claim.
- An F-row weakened but the requirements status, decision-record reason, "why not" row or conclusion left at the old strength.
- A register row updated but the report's duplicate published copy left on the older draft.
- A citation changed in the report but not in the corresponding decision record or table row.
