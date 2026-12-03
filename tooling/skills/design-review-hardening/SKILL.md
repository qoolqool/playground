---
name: design-review-hardening
description: Harden a design document or doc set against an adversarial reviewer without churn. Triage each finding as fix, reject with the citation, or reframe as a recorded decision; then fix the recurring defect classes that external reviewers actually find — untested claims, no-op consequences, compound requirements, arithmetic that does not close, stale cross-references after renumbering, and figures that drift from the text. Use on reviews with phrases like "Fix before approval", "the reviewer flagged", "blocking issues", "re-review", "can you check this review makes sense", when approval is next and no external review has arrived so the findings must be self-generated, when a doc set must pass a gate review, board, or procurement scrutiny, or before a document's first external review — run the pre-review sweep (operation-state matrix, site-and-cite census, lens discipline, wire closure) to cut review rounds. Instances come from a financial-infrastructure and ledger design class; the patterns are domain-neutral.
---

# Harden a design doc against review

A reviewer reads one document at a time and finds what the author cannot see: rules with no test, effects that do nothing, arithmetic that does not close, and references that drift as the doc changes. Each round is cheap for the reviewer and expensive for you, because a naive fix produces the next round's findings.

The work is therefore two things at once: judge each finding honestly, and fix the class of defect rather than its instance.

## When to use

- A review arrives with "Fix before approval", "Blocking", "Must fix", or a numbered list of gaps.
- The user asks whether a review makes sense, or to triage it before acting.
- A design doc is going to a gate, board, or customer, and you want its own contradictions found first.
- A previous round's fixes have landed and a new round is expected.
- A document is heading to its first external review and the round count should be compressed. Run the pre-review sweep below before submitting; the late-round defect classes are all sweepable in one afternoon.
- Approval is next and no external review arrived. Run the pass yourself: the last round's fixes are the newest, least-reviewed text in the document.

Not for wording-only polishing. Use a humanizer pass for that.

## Reading the worked instances in another domain

The 131 instances in `references/defect-catalogue.md` come from one class of system — a
settlement and ledger platform — because that is where the classes were found. The
patterns are not financial. If your design is a data platform, an auth service, a
scheduler or a network overlay, read the instance for its shape and translate the
vocabulary:

| In the instances | Read as |
| --- | --- |
| settlement, transfer, settles | the operation under test completes |
| ledger | the store of record |
| custodian, attestor | an independent third party |
| orderer, sequencer, ordering component | the component that fixes order or consensus |
| quorum | the consensus threshold |
| payer, beneficiary | the counterparts of an interaction |
| obligation, open record | an unfinished unit of work with an owner |
| re-pin, lapse, freeze | re-declaration, expiry, suspension |
| corridor, route | a channel, tenant or path |
| endorsement, validation | attestation by a participant |

Substitute your own nouns and the check still runs unchanged: "write one failing test
for this requirement", "grep the verification plan for every requirement id", "state the
threshold against the configuration in force". A class that only makes sense with one of
these nouns is a class you should restate in your domain's terms, not skip.

## Honesty rule

A reviewer can be wrong, and the document can already answer them. Both happen often, and both look like work you could do instead of the harder thing.

Never silently comply. For every finding, land in exactly one of four buckets and say which:

1. **Valid — fix it.**
2. **Valid, but the choice is not mine** — record it as a decision or open question with a proposal and a named owner, and say what the proposal is.
3. **Invalid — the document already says this.** Answer with the quotation and the section. Do not "fix" a non-defect; a reworded rule invites the next round.
4. **Valid finding, wrong fix.** Implement a different fix and explain why. Reviewers propose mechanisms; you own the mechanism's consequences.

Four refinements the long rounds teach:

- **Triage each ask, not each finding.** A finding bundles an observation and one or more asks. The observation can be valid while its proposed mechanism is rejected, and one ask can belong to another document while another is yours. Report the split per finding rather than forcing one verdict over a bundle.
- **A recorded decision is a citation.** Bucket 3 also covers "the document already decided against this". When a reviewer proposes a mechanism the design consciously rejected, answer with the decision row, its alternative column, and the rule the proposal would break. Rewording a recorded rejection into compliance un-decides a decision.
- **A read can be the rule.** A proposal to relax consistency on a read path, such as stale-tolerant reads, sharding a checked key, or read-committed staging, is a proposal to weaken the requirement whose enforcement is that read. Name the requirement first. If the read is the enforcement, the relaxation is a rules change, not an optimisation.
- **Deflect with a wire, not a silence.** When an ask belongs to a sibling document, quote the requirement that already owns it there, and reference that mechanism rather than restating its rule. The answer is the other document's id; the fix in yours, if any, is a reference.

Report the buckets back to the user. A round where you reject three findings with citations is a better round than one where you silently apply them.

## Procedure

1. **Verify before editing.** For each finding, find the actual text. Reviews quote from memory and mix up requirement numbers, so confirm the current wording, the current numbering, and whether another doc already answers it. This is the step that prevents both false fixes and false rejections.
2. **Classify** each finding into a defect class from `references/defect-catalogue.md`. The class determines the fix shape; the reviewer's sentence determines only the instance.
3. **Fix requirements first, then body, then tables, then verification, then figures.** Editing out of that order creates orphaned references in the sections you have not touched yet.
4. **Split compound requirements.** One obligation per requirement, each independently testable. Expect renumbering to ripple: verification steps, decision rows, captions, and any other doc that cites the id.
5. **Wire every new rule to a test.** A requirement with no verification step is a wish. When you add a consequence, add the step that proves it fires.
6. **Re-derive the arithmetic, worst case.** Quorum against node count, lease against objective, bound against bound, cap against configuration. Write each derivation out with every error term in it, and ask which terms the text silently assumes are zero: clock skew, sampling error, retry, the sequencer's own drift. A bound quoted at the best case is a wrong bound, not a rounded one. Then ask how many times the parameter appears in the chain, because a tolerance that looks safe once can be doubled by its own coefficient. Then do the same for every **threshold**: write the number, the noun it counts, and the state in which that noun can be counted two ways. Members, nodes, parties and signatures change population as a side effect of other rules, so a threshold keyed to one of them can be true and false at the same time. For any value model, also write the **conservation identity** as a named rule: what enters, what moves, what leaves, and what the total equals at a boundary. Recompute it over every writer after any change to an operation's effects. The identity is the cheapest instrument for catching a fix that moves value in the wrong place. The exception paths, recovery, lapse, re-pin and refusal exits, are the ones the original figure was written without; recompute under each of them.
7. **Mechanical checks, not read-throughs.** Run `scripts/audit_citations.py`, `scripts/audit_figures.py`, `scripts/audit_readiness_refs.py`, `scripts/audit_tables.py`, `scripts/audit_stacking.py`, `scripts/audit_step_assertions.py`, `scripts/audit_wires.py` `scripts/gen_readiness.py` and `scripts/compare_citations.py` before declaring the round done. The readiness checker is the one that catches a cell no longer matching its document's plan: coverage in both directions, the form of each list, and, with a lens-to-rule map, whether a cell cites a step whose tags belong to another lens. They find what a human pass misses at 3am. Semantic judgement still needs you: the scripts prove an id exists, not that it says what you claim.
8. **Regenerate derived artefacts** (index, register, dependency lists, captions) and re-run the whole-document gate, not just the edited file. Evidence tables that cite verification step numbers are the most drift-prone artefact in the document: inserting one step shifts every later reference, so re-derive them mechanically after any insertion.
9. **Verify every claim about an external source.** If the document says a standard, a paper or a platform behaves in a certain way, fetch it and search for the claim. Cited authorities are the least-checked text in a design doc and the cheapest to get wrong. Message names, message-type pairings and field numbers are external claims of the same kind: a document that names a response message which does not exist, or a field a rail does not carry, is wrong in a way that reads authoritative. A claim that matters to a requirement must survive the search or be attributed to the design itself.
10. **Re-read what you just wrote, as its own sentence.** After any edit, read the amended requirement alone and ask whether every clause shares one subject. A fix applied to the wrong requirement reads perfectly well in place and is invisible to a diff skim, because the sentence is grammatical and the idea is sound, just filed under the wrong heading.
11. **Hunt the prohibition you just created.** For every "must not begin", "must not", "only if" you add, search the set for another rule that mandates that exact action in that state. Two requirements can each be individually correct and jointly unexecutable, which is worse than either being wrong. If they conflict, the prohibition earns the exception, not the mandate.
12. **Check a new mechanism against the document's global invariants.** Determinism, no external call, no random source, no third-party code, no key at rest. A mechanism added to satisfy one requirement routinely violates one of these, and the violation is only visible if you test the new sentence against the invariants list.
13. **Before amending a rule, list the places it is stated.** Requirement, running text, decision row, risk row, goal, open question, out of scope. Grep the distinctive noun rather than the id, because the running text never cites ids, and propagate the change to all of them in one pass. Then grep the vocabulary the *other* rail uses, because a paragraph restating the rule often restates it in another system's words: a rule corrected to name the issuing institution on the card rail and the creditor agent on the other left an opening paragraph that still said every instruction names its creditor agent, and neither the id nor the new nouns found it.
14. **Never reduce test coverage.** When a step must change, add alongside it and delete only what you can name as redundant. A replaced step is the only defect in this skill that removes existing evidence, and it is invisible in a diff because the step count stays the same.
15. **Cite the sentence, not the subject.** Before citing a requirement from another document, read its text and find the specific claim you are borrowing. A citation that covers three claims and only two are there passes every automatic check, because the id resolves. Run `scripts/compare_citations.py <design-dir> --suggest` over the whole set each round: it ranks every cross-document citation by how much of the citing clause its target carries and names the target document's better match where one exists. Read the tail, and where a sentence carries three claims, split it into three citations rather than pointing all three at the rule that owns the topic.
16. **When a rule has no owner, write it where it belongs.** Two documents citing a third for a rule the third does not state is the signal. Add the requirement to the owning document, then reduce the other places to a citation plus, where the platform is genuinely unknown, an assumption that the platform behaves as the rule states.
17. **After correcting a claim, grep the consequences of the old claim, not just its noun.** A correction changes a behaviour, and the sentences that described the old behaviour do not contain the rule's name. If a rule said ordering was unavailable and now says it continues, search for the effects: unavailable, blocked, stops, resumes, halts. The instances cluster in risk rows and test steps, which quote the behaviour rather than cite the rule.
18. **Edit tables structurally.** After any table edit, run the table audit, then re-read the row against its header: a value added to a row can leave the row one cell wider than the table, which renders silently wrong. Then check the sentence that introduces the table: a count in the running text ("three things", "four reasons") must match the rows beneath it, and the intro must describe the columns the table actually has.
19. **A split is a renumbering plus a re-summarising.** When one requirement becomes two, the citations move but the summaries do not: risk rows, readiness cells, open questions and the running text still name the old id or describe the old scope. Grep the previous identifier and the old requirement's subject after the split, not just the citation audit's report.
20. **An insert beside a sentence often leaves both.** Adding a paragraph next to an existing one produced an open-question intro that said the same thing twice in a row. Re-read the whole section after an insert, not the inserted text alone.
21. **Check whether any requirement is gated by an open question.** A rule whose content is settled at a gate later than the approval it rides on is not yet a rule. Adopt the proposal as written unless overturned, or make approval conditional, and say so where the requirement lives.
22. **Answer the reviewer** with a per-item disposition: accepted, rejected with citation, or reframed as a decision. Name anything you changed that they did not ask for, and why. When a requirement changes shape, re-read every step that cites it: an existing citation proves the step still points somewhere, not that it still tests the rule.
23. **Run a self-review pass when approval is next and no reviewer text arrives.** Generate the findings yourself, and disposition them in the same four buckets, saying they are self-generated. The highest-yield self-checks, in order: recompute the conservation identity over every writer; find the performing step for every summary claim of a measurement; re-read the previous round's fix, which is the newest unreviewed text in the document, against every state the rule, row or table it amended enumerates; and re-read each readiness cell against the content of the steps it cites, because a renumbering can shift a citation onto a live but wrong step. A defect caught here is one an external round will not send back.
24. **Run the scope-spine check on every round.** The production scope is the requirements spine, and documents make claims against it that no wire records: an attribution the scope does not state, or a scope figure, class, owner or deadline restated with no cite at all. Extract the wire map, read every document↔scope wire in both directions at its target, then inventory the document's uncited scope-shaped claims and home each in the scope or drop the attribution. A false attribution resolves green in every mechanical gate, because no link exists to fail (class 85).
25. **Run the spine-realignment pass whenever the numbering moves.** A regroup, split, insertion or reordering of the production scope renumbers every rule, and every citation in the set goes on resolving while pointing at the wrong rule. Snapshot the tree, build the old->new map from the two versions of the spine, assert it is a bijection over both numberings, then remap in this order: the spine's own running text, steps, readiness cells and captions; every other document's coded citations; the figure labels; the captions last. `scripts/remap_scope_refs.py` does the moving and refuses to write unless the map is a bijection, and `scripts/audit_scope_align.py` is the pass that proves the result. Never read a preserved citation count as evidence that the right citations were preserved: the count survives a permutation, the mapping does not. The same pass serves any document other designs cite, not only the scope: point `--before/--after` at it. A **split** is not a renumber, and the tool refuses a non-bijective pairing for that reason: name the shift with `--map` and resolve the split rule's own citations by hand, because only the reader knows which of the new rules a given citation meant (class 122).

26. **Verify a gate's clauses in the owning rule before calling it closable.** A gate is a promise about text you do not own, and its clauses are exactly where a citing document drifts. Open the owning rule, find the sentence for each clause, and quote it in the round report. A clause that lives only in the other document's running text, a table row or a decision row is not in force — keep the gate and name the missing clause rather than re-deriving your own rule to match the other document's running text (class 125). After a sibling regroup, re-read every gate row: the link, the request id and the rule your document quotes must name one rule, and that rule must still carry every clause the gate lists (class 130).

27. **Stop when the round finds only bookkeeping.** A long review converges: the last rounds find a stale citation, a count that says "two" above three rows, a recovery sentence naming a lapsed value. When a round's findings are all of that kind, say so, make the small fixes, and move the remaining questions to the documents that own them instead of opening another pass on yours. Every further pass over a document that cites itself densely will find another instance of the same classes, and none of them changes whether the design is right. The signal is a reviewer writing "I would stop editing here" — take it, and hand off the gate checks as a list of claims to verify at their sources.

## The pre-review sweep

A long hardening run is a record of a document surfacing its own structure one layer at a time. The late rounds were not the reviewer being difficult; they were two systematic passes nobody had run: interactions between rules, and rules stated in the wrong place. Run these sweeps before the first external submission, and again after any round that adds or amends a rule. Each sweep is an afternoon. Each sweep it saves is a review round someone else does not have to write.

**The operation-state matrix.** List every operation the document permits — each transfer, return, release, sweep, mint, burn, lapse, lift, retirement — down one axis, and every state that can gate one across the other: halts, freezes, cut-offs, lapses, retirement, staleness, overruns, and the blocking states of every sibling rule. Fill every cell with four answers: who wins when two states hold at once, what the suspended duty does meanwhile, which clock owns each reserved quantity, and what happens at each clock's expiry. The empty cells and the shrugs are the next two review rounds. Classes 70 and 71 name the two shrugs this pass finds most often: precedence left unstated between two duties that can hold together, and suspension causes conflated because both look like "it waits".

**The site-and-cite census.** Every normative claim must live in a requirement; rows and running text restate. Read each permissive rule alone and ask whether any operation it appears to permit is refused elsewhere in the set; the permitting rule carries its own carve-out with a cite (class 77). Grep the state tables for verdicts — cannot, must, only, is refused — and home each narrowing in the requirement it amends (class 78). For every assertion in every step, name the rule whose failure makes that assertion pass or fail, and cite that rule per assertion, not per topic (class 76). Count the assertions per step with `scripts/audit_step_assertions.py` and split the bundled ones before a reviewer has to ask (class 79); a step that carries a refusal and its continuation splits regardless of count.

**Lens discipline.** Each readiness row names a requirement the owner can act on, and where the concern is containment, the drill or step that rehearses it (class 80). Each lens cites only the steps that inject its failure or measure its bound; a lens that cites everything proves where to look for nothing (class 81). The union of all lenses still covers every step, or the orphan is named as redundant, not dropped.

**The citation claim pass.** Reading a citation at its target is the check nobody runs at scale: the resolver proves the id exists, and the sentence can name a claim the rule does not carry. `scripts/compare_citations.py <design-dir>` makes it a whole-set pass — for every `[DOC-Rn](path#rn)` it prints the citing clause, the target rule's opening text, the share of the clause's vocabulary the target carries, the clause's terms the target does not mention, and with `--suggest` the rule in the target document that matches the clause better. It separates two rows no lexical check can judge: a citation inside a table row, and a clause whose meaning is in the antecedent ("that distinction is what every bound below is written against"). Read the tail, not the head, and never verdict from the score — a correct citation to a rule that says "carries the original correlation id and the originating request id" scores 0.00 against a clause that says "the end-to-end identifier". What the pass actually finds is the citation whose target is plainly about something else: a registry row whose capacity citation had been renumbered twice and now pointed at the validity-envelope rule; a scope sentence citing the sequencing design's fault classification for its quorum and change rules; a connectivity sentence citing an identity rule for a placement fact. None of the three scored low for a vocabulary reason — the printed target is what lets a reader see the mismatch — so the pass earns its place by putting every citing clause and its target side by side, once per round, for the whole set. Fix them in the citing document, one claim per rule.

**Wire closure.** Run `scripts/audit_wires.py` and read every cross-document citation at its target before submitting. Quote the target sentence in the round report. A wire you cite is yours to confirm: deferring it spends the reviewer's round on your references, and the deferral itself recurs round after round until you do the read (class 82).

**The spine-renumber pass.** A renumber is the one edit that fails silently everywhere at once. The ids resolve, the audits are green, and every reference now names a different rule. Run it in this order and never reorder the steps: snapshot the whole tree; build the map by matching rule texts between the old and new spine and assert it is a bijection (a pairing that is not one-to-one is a rewrite, not a renumber); remap the spine's own references; remap every other document's coded references; rebuild the figures whose labels carry numbers; then the captions, last, because a caption is a claim about a drawing that has just changed. Three things bite in this pass, and all three are in the class list: a reference inside a requirement body that the author already moved gets mapped twice and the rule starts citing itself (class 120); a figure label was authored in an older numbering still, so the map lands on a live rule that is wrong (class 118); and a path rebuilt by a greedy match names its target twice, which resolves in no renderer (class 119). Then read the readiness cells and the step tags against the rules they now name, because the map cannot tell you that a step's subject moved with its number.

**The scope-spine check.** The wire audit resolves only the links that exist, so a claim attributed to the production scope that the scope does not state — or a scope figure, class or owner restated with no cite — passes every gate. Read every document↔scope wire in both directions at its target, then inventory the document's uncited scope-shaped claims: classes, numbers, caps, owners, deadlines, pauses. Home each one in the scope as a cited rule or drop the attribution (class 85). These are the findings a reviewer holding only the scope sends back in one read.

**The key-and-retry pass.** Duplicate detection is the one mechanism whose defects are invisible until a counterparty retries. For every key: list its elements and say which party writes each, then ask whether a retry rewrites any of them (class 87); list every message that carries it and put the operation into the key where more than one does (class 88); name which outcomes are terminal, because a rule that returns the original outcome can outlaw the retry it also instructs (class 86); state the key's cycle and keep the retention strictly below it (class 90); and ask who is entitled to create a record against the key, because a record that blocks a payment is a weapon in another participant's hands (class 92). Then take every read path — a status request, a poll, a lookup — and check it is not keyed like a write (class 89).

**The compensation pass.** For every reversal, return, cancellation and advice: what happens if it arrives before its original, what if the original arrives afterwards, and has the sender already moved value? Separate an assertion, which justifies blocking the original, from a request, which can be declined and justifies nothing (class 91).

**The carrier pass.** Every distinction the document requires needs a physical home. For each required code, field or flag, name the element that carries it on each rail, say which values the standard already assigns, and say what happens when the free range runs out (class 93). While there, check each rule's nouns against the rail's actual field and message inventory: a rule whose noun does not exist on one of the rails it governs is unimplementable there (class 94).

**The standalone read.** Read the document as a reader who has none of its siblings. Every borrowed term — a set, a cap, a phase, a named figure — needs one clause of meaning and the rule that owns it (class 98).

**The named-interaction pass.** Grep the document for the verbs that imply another message: query, notify, confirm, resend, poll, acknowledge. For each, find the message that carries it (class 100). Where a message does not exist, decide in the same breath whether to build it or to delete the instruction — a service added later arrives after the key model is fixed and will collide with it. Where one does exist and was added late, check it against the four questions before moving on: what keys it, where its own identity lives, which existing service on that rail it might duplicate, and what it answers in each state the design defines (classes 101 to 103). Then ask whether the value it depends on is legal in every scope the publishing artefact serves (class 104).

**The bolt-on check.** A mechanism that keeps generating findings round after round is not being worded badly; it is in the wrong place. When a third consecutive round's findings land on one mechanism, stop patching and ask who owns that interaction: the answer is usually a sibling document whose entire subject it is. Folding it there removes a class of collisions; leaving it here means the next round finds the next interaction. Say which you chose and why, because "one more round will settle it" is what the last two rounds said.

**The direction pass.** For every interaction the document describes, list who originates and who answers. Rules are usually written for the participant's direction only, so when the design gains a message it sends — a notification, an advice, a push, a report — check it for the five properties the inbound rules already assume: a key or correlation the receiver can match, an identity the receiver can verify, integrity in the receiving direction, a delivery-failure path, and an acknowledgement with a stated outcome for silence (class 114). Then check the entitlement of whoever acts on it: an authority the message asserts about itself is not checked at all (class 105).

**The exemption and supersession pass.** For every exemption, list the checks the rule it names actually contains and say which still apply (class 108). For every state a participant is told, ask what happens if that state changes afterwards and which message says so (class 110). And for every answer a privileged party can receive, compare "not yours" with "not there": if they differ, the design has an oracle (class 109).

## Edit playbooks

The taxonomy above describes defects a *review* finds. Every defect in a long hardening run is actually created by an *edit*, and the taxonomy has no entry for that. These playbooks are the missing half: what each kind of edit obliges you to do next. Run the one that matches your edit before you leave the document.

**Amending a rule** — a requirement's meaning changes but its id stays.
1. List every place the rule is stated before you touch it: the requirement, the explanatory text, the decision row, the risk row, the goal it serves, the open question that proposes it, and the out-of-scope entry if it has one. Grep the rule's distinctive noun, not the id, because the running text does not cite ids.
2. Amend them together. A qualifier added to a requirement and to none of the running text is the most common way a document starts contradicting itself, and it reads as consistent to anyone who only checks the requirement.
3. Re-read every verification step that cites the id, in full. The citation stays valid while the step describes the previous rule.

**Adding a rule** — a new obligation, usually with a new id.
1. Give it a step, and make the step able to fail: an injection, an observation, a refusal.
2. Put the new id in a lens, or it becomes evidence nobody is waiting for.
3. Ask whether the new rule forbids anything another rule mandates in that state, and whether it needs a mechanism that violates a stated invariant.

**Splitting a requirement** — one rule becomes two, and the ids shift.
1. Renumber, then grep the **previous** identifier and the old subject across every table, lens cell, risk row and open question. The citation audit only sees ids; the summaries describe behaviour.
2. Re-read each summary that named the old rule: it now needs to say which of the two it meant.
3. Check no requirement now depends on one that lost the clause it relied on, and that no open question has been resolved by the split yet still stands.

**Replacing a test** — the highest-risk edit in the set.
1. Write down which clauses the existing step uniquely covers before deleting a word of it. A step often covers two things, one named in its citation and one only described.
2. Add the new test alongside, and delete the old only once you can name the requirement clause that no longer needs it.
3. Coverage must be monotonic: after any edit to a verification plan, every requirement's every clause is still tested by something. A renumbering is not a licence to rewrite a step.

**Adding or changing a bound** — a latency, tolerance, timeout, objective.
1. Name the interval the bound is measured against, and confirm the document defines that interval. A bound against an undefined epoch means nothing.
2. Check the domain: which values make the derivation undefined or absurd? State the feasibility condition, because a formula that divides by two goes negative silently.
2a. If the bound is a **threshold**, name the population it counts and confirm that population is not also countable another way in the same document. A threshold over a noun whose population another rule changes is the defect this playbook most often misses.
3. Say which error terms are included and which are assumed away, and whether the assumed-away terms are provably small.

**Correcting an attribution** — the document claims what an external source says.
1. Fetch the source and search for the claim, not for its paraphrase.
2. Grep the claim's vocabulary across the document afterwards. Attribution tends to appear in three places, the table row you were shown, a requirement, and a risk row, and fixing the one you were shown leaves the other two asserting it.
3. If the distinction still matters, own it as the design's own, in every place at once.

**Correcting a claim** — the document asserted something and now asserts something else.
1. Grep the consequences, not the claim. If the claim was "ordering is unavailable", the stragglers say "unavailable", "blocked", "no commits", not the rule's name.
2. Look in risk rows and test steps first. Both restate behaviour rather than citing the rule, so both keep the old story longest.
3. State the mechanism premise the new claim rests on. "Ordering continues" is only true if the revoked nodes still participate in consensus; if that is not written down, the correction is still a guess.

**Citing a rule from another document** — borrowing a claim rather than a mechanism.
1. Read the target requirement's text and find the sentence that carries the claim. If it is not there, the rule has no owner.
2. If no document owns it, write it in the document that governs the mechanism, then cite that. An assumption in one place and a promise in another is not a rule.
3. Reduce the rest to a citation, and keep an assumption only for what the platform, not the document, must satisfy.

**Editing a table** — adding, removing or rewording a row.
1. Run `scripts/audit_tables.py`. A cell too many is invisible in a diff and renders the row wrong.
2. Re-read the row against the column headers, because a value can be in the right count but the wrong column.
3. Re-read the sentence that introduces the table: any count in the running text must match the rows, and any description of the columns must match the headers.

**Splitting a stacked sentence** — the edit that fixes readability without losing content.
1. Name each claim in the sentence before cutting. A stacked sentence usually carries three or four, and the risk is dropping one.
2. Split at the second relative clause or the second subordinator, not at the commas, which follow the stacking rather than the meaning.
3. Keep every citation attached to the claim it supports, and re-read the split version for a claim that now reads as its own rule when it was a consequence.

**Renumbering or inserting** — requirements or verification steps.
1. Re-derive every number quoted elsewhere: evidence tables, cross-references, captions, and the running text that says "step N".
2. Run the citation, figure and readiness audits before editing anything else, because the drift surfaces three documents away.
3. Never apply an arithmetic offset, even when the shift looks uniform. Rebuild the numbering deterministically from the list, then re-derive each citation from the content of the cited step. An offset lands a citation on a live step that says something else, and every audit passes.

## Writing rules

Three rules govern the writing itself. They are requirements, not preferences, and each has a check.

**No stacked clauses.** One sentence carries one claim. A second relative clause on the same noun is the tell, and so is a second "which", "where", "so that" or "because" opening before the first has closed. Give the second claim its own sentence. Length is not the problem: a 40-word sentence with one claim and one citation reads fine, while a 30-word sentence with two relative clauses does not. Run `scripts/audit_stacking.py` after any edit that touches running text.

*Stacked.* "The target is one node per premise and the launch configuration is the concentrated one the scope records and governs by decision, where one party alone holds a quorum."

*Split.* "The target is one node per premise. At launch the set is concentrated as the scope records, so one party alone holds a quorum."

**Every numbered claim is one obligation.** A requirement or a test step that carries three obligations cannot fail one at a time, so nobody knows which part broke. This is the split-compound-requirements rule from the procedure, applied to steps as well: "Confirm A, that B, that C and that D" is four checks with three of them invisible.

**No change history in the document.** A revision note, a count of added requirements or a review trail belongs in the repository's change log, not in the design. A reader approving the design should see the design. The date states the latest revision; the log states what changed.

**A consequence is not a rule.** When a sentence states a rule and then a consequence, a reader who splits it later can promote the consequence into a rule of its own. Keep consequence sentences separate from normative ones, and check the split version still reads as derived rather than as specified.

## The defect classes that recur

Full catalogue with examples in `references/defect-catalogue.md` (131 classes). One line per class; the catalogue entry carries the instance and the fix shape:

| Class | What it looks like | The check that catches it |
| --- | --- | --- |
| Untested claim | A rule states a behaviour; no step proves it | Every requirement id appears in a verification step |
| No-op consequence | "halt X above the cap" when X above the cap is already withheld | Ask what observable state changes when the rule fires |
| Compound requirement | Four obligations in one sentence | Split until each clause can fail alone |
| Two sources of truth | The same topology described in two sections, drifting | One normative description; others point at it |
| Arithmetic that does not close | Lease equal to the restore objective; quorum for n=3 | Recompute every dependent figure from its rule |
| Silent gap | A mode with no rule: no observer, no owner, no bound | Enumerate states; ask who acts in each |
| Unstated prerequisite | A standby in a location that may not exist | Every noun the rule assumes must be established elsewhere |
| Reference drift | Step numbers, requirement ids, caption ids after a renumber | Mechanical audit, not memory |
| Wrong-threat test | A drill for one node when the rule is about a party | Redo the test at the scale the rule exists for |
| Ownership of a figure | A risk limit "confirmed at the performance review" | Match the confirming forum to the kind of number |
| Scope after transition | A rule that only makes sense before migration | State the scope in the requirement, not the running text |
| Table contradicts text | Decision row fixes an option the requirement leaves open | Cross-read tables against requirements |
| Undeclared dependency | Doc cites another doc with no dependency edge | Dependency list derived from citations |
| Vocabulary leak | Vendor terms in a doc that claims neutrality | Term census against the declared position |
| Stale figure | The text changed; the drawing, its caption or its embedded cards did not | Any change to placement, counts, phases or requirement ids triggers a figure review |
| Style defects the set bans | A style rule the set enforces elsewhere, applied to nothing in the new paragraph | House-rule lint on every edited file, including one-line edits |
| Best-case bound | A window or tolerance quoted with its error terms left out | Derive it with every term included, and name the ones assumed zero |
| Parameter at its own limit | A tolerance set equal to the thing it must stay well inside | Multiply the parameter by its coefficient and compare with the limit |
| Guarantee vs recorded configuration | A requirement asserts a property the recorded deployment cannot have | For each guarantee, name the configuration it needs and read the recorded one |
| Behaviour stated three ways | A mode described in the requirement, the running text and an open question, each differently | Grep every mode word and compare the three |
| Unverified attribution | A claim about what a cited paper or standard says | Fetch the source and search it; attribute to the design if absent |
| Looser than the rule it defers to | A local bound weaker than the target document's bound for the same thing | Compare the two numerically, not by reading |
| Enumeration missing a field | A deferring document's field list omits one the citing rule requires | Diff the citing requirement's list against the deferring list |
| Platform vocabulary the platform lacks | "Gas bounds" on a platform with no metering | For each mechanism noun, confirm the named platform has the mechanism |
| Non-claim contradicted later | A document says it leaves a decision open, then decides it | Grep the non-claims and check the rest of the document honours them |
| Misfiled clause | A fix applied to the requirement that looked nearest, not the one whose subject it shares | Read the amended requirement alone and check every clause has one subject |
| Mutually blocking rules | One rule forbids the action another mandates in the same state | For each prohibition, search for a mandate of that action |
| Fix violates a neighbouring invariant | A mechanism added for one rule breaks determinism, isolation or custody | Test the new sentence against the document's invariants list |
| Stale test | A step tests the rule's previous shape, and still cites the right id | Re-read every step citing a requirement whose shape changed |
| Claim borrowed from another document | A table asserts behaviour this document does not own, uncited | Every behavioural claim in a row names the rule that owns it |
| Test coverage regression | A step is rewritten to test something new, and the clause it used to test is tested by nothing | Write down which clauses a step uniquely covers before deleting any of it |
| Amendment not propagated | A qualifier is added to the requirement and the running text still states the unqualified version | List every place the rule appears and amend them in one pass |
| Derivation without a domain | A formula with no statement of when it produces a sensible value | Ask which variable values make it undefined or absurd, and whether they are reachable |
| Half-corrected attribution | A claim about a source is corrected where the reviewer pointed, and left standing elsewhere | Grep the claim's distinctive vocabulary; attribution clusters verbatim |
| Goal contradicting a requirement | A goal or non-goal describes behaviour the requirements do not have | Read the goals against the requirements; every goal is entailed by a rule |
| Bound without its reference interval | A bound stated against an interval the document never defines | Name the interval in the same sentence, and define it somewhere |
| Mechanism precondition left implicit | A mechanism specified without the condition it depends on | Ask who must hold which secret, read which state, deploy what first |
| Unexecutable test | A step an operator cannot carry out, or one that would prove something else | Read each step as an instruction and ask who performs it, how |
| Correction not propagated to its consequences | A behaviour is fixed and the sentences describing the old behaviour stay | Grep the effect words, not the rule's name |
| Malformed table | A row one cell wider than the table, silent in a diff | Cell-count audit, then the row against its headers |
| Requirement defers to the narrative | A requirement points at "the section below" or "as stated elsewhere" | A requirement must carry its own rule |
| Untestable expectation | "is expected to", "should normally", in a requirement | Rewrite as a bound, or move it to an assumption with a test |
| Impossible-state assertion | A step asserts an outcome in a state where it cannot occur | Ask whether the preconditions of the assertion hold in that state |
| Count in the text disagrees with its list | "Three things" above four rows | Count the rows, not the memory |
| Stacked clauses | A 100-word sentence with a second relative clause on one noun | Length plus connective count, then split at the second clause |
| One term, two scopes | "Revoked" meaning signatures withdrawn in one clause, participation withdrawn in another | Define the term once and use it in one sense |
| Threshold counts the wrong population | "Fewer than four members" applied while two members and four voting sequencers coexist | Write the number, the noun, and the state where that noun counts two ways |
| Threshold fixed while the configuration varies | "Below three sequencers" on a set a removal has taken to three members, whose quorum is two | State the threshold against the configuration in force, or recompute per size |
| Scope claim with no wire | A document names the payment scope as the source of a class, figure or owner that no scope rule states | Read every document↔scope wire both ways; home each scope-shaped claim or drop the attribution |
| Citation to a requirement that does not carry the claim | A citation to the requirement that owns the topic, not the sentence | Read the target text for the sub-claim, not the subject |
| Unowned rule cited as if owned | Two documents cite a third for a rule the third does not state | Name the owning document; if you cannot, nobody owns it |
| Fallback not independent of what it checks | An attestation signed by the party whose behaviour it evidences | List who operates the control and who could break the thing it checks |
| Conformance vocabulary diverges from the source | A mapping table renames the paper's concepts | Carry the source's own term beside yours |
| Comparison operator mismatch | "Must be equal" in one rule and "must never exceed" in another, over one quantity | List the operator and the state each rule applies in |
| Limit computed from the limited party's own report | A ceiling derived from the number the constrained component reports | Name who produces the input and who is constrained |
| Check with no unavailable path | A reconciliation specified for pass and disagree, silent on cannot-run | Ask what it does in all four states |
| Waiting state with no exit bound | A hold that lifts when a read returns, with nothing if it never does | Ask what happens if the awaited event never arrives |
| Stop state with no named release | A halt whose release no mechanism can produce, or none named | Name the actor and the evidence for every release |
| Several terms for one unit | "Epoch", "transfer epoch" and "transfer cycle" for one period | Count the names per unit, and per inherited period |
| Orphan rule | A rule that lives in the running text, a rollout step or an open question only | Every "must" outside the requirements names its owner |
| Placeholder value in a rule | "A stated fraction", "the terms allow", with no figure anywhere | Find the document that states it, or fix it |
| Test covers one member of an enumerated set | Nine mandatory fields, one tested | Count the enumeration, then the cases |
| Requirement gated by a later open question | A rule whose content is decided after the approval it rides on | Name each dependent requirement and gate date |
| Claimed measurement with no performing step | The text or a lens says something is measured; no step measures it | Find the performing step for every evidence claim in a summary |
| Check bound to the wrong reference | A precondition reads unreadable state, gates the wrong event, or checks the wrong party | Name the state read, the event gated, the party constrained |
| Arithmetic-shifted citation | A renumbering offset lands a citation on a live but wrong step | Re-derive each citation from content; never shift by offset |
| Refusal with no continuation | An operation refuses and strands the work with no next state | Name what moves the work after every refusal |
| Refusal with mandated side effects | A rule requires refusing and recording in one transaction | Put the evidence in a transaction that succeeds |
| Exception path breaks the arithmetic | A figure closes on the main path and not on a recovery path | Recompute over every path that writes the quantity |
| Writer change without recomputing the identity | An effect changes and the conservation identity is not redone | Recompute the identity over every writer after any effect change |
| Cause enumeration instead of state | A rule lists a condition's causes instead of the condition | State the state predicate; let causes live where they are defined |
| Writer column incomplete | An operation writes a key the key's writer list omits | Derive writer lists from effect columns and diff |
| Precedence between overlapping duties unstated | Two rules can both govern one operation in one state; neither says which wins | List every state that gates each operation; name the winner per pair and the loser's continuation |
| Suspension cause conflated | Freeze and halt both "block", but they hold different things | Ask who holds each reserved quantity during each cause, and at each cause's own expiry |
| Near-vacuous invariant | An identity stated as checkable, whose live checks go unnamed | Name the comparisons that can actually disagree; label the rest true by construction |
| Prior fix not tested against the enumerated states | The last round's fix misfires on a state its own table enumerates | Re-read the amended sentence against every state the rule, row or table enumerates |
| Quantity computed at two aggregations | A per-holder subtraction inside a total-level identity | Write the population beside every arithmetic operand |
| Compared quantity typed as a flag | Rules compare amounts against a quantity never typed | Every compared quantity has a type and units at its definition site |
| Step citation covers the topic, not the assertion | A multi-refusal step cites the rules of only half its assertions | Name the rule per assertion; one refusal, one cite |
| Exception visible only in the refusing rule | The permitting rule implies an operation another rule refuses | Read each permissive rule alone; carry the carve-out with its cite |
| Carve-out lives only in a table row | A row narrows a rule no requirement carries | Grep tables for verdicts; home each narrowing in a requirement |
| Compound verification step | One step, several outcomes; a failure cannot be attributed | Count assertions per step; four or more is a split candidate, refusal plus continuation always |
| Lens row with no owner action | A readiness row with a topic and no rule or drill | Name the requirement and the drill in the row |
| Evidence inflation in a lens | A lens citing every step that touches its topic | Keep only steps that inject its failure or measure its bound |
| Wire left open across rounds | A cross-document reference deflected round after round | Read every wire at its target before submitting; quote the confirming sentence in the report |
| Duplicate rule outlaws its own retry | "A duplicate returns the original outcome" plus "retry a retryable failure with the same key" | Name which outcomes are terminal; leave the retryable key unconsumed |
| Key element the retry rewrites | An 8583 key including the transmission timestamp a retransmission regenerates | Ask who writes each key element and whether a retry writes it again |
| Key not scoped to the operation | One UETR keying the instruction, its return and its cancellation | Put the message definition, and the processing code where one type selects several services, into the key |
| Read keyed like a write | A status request carrying the subject's key, so every poll returns the first answer | Key a read on its own reference and re-evaluate it every time |
| Key cycle shorter than its retention | A month-and-day date field with evidence retained past a year | Keep the retention strictly below the key's cycle, or widen the key |
| Compensation before its original | A reversal rejected as unknown, then the original settles | Record the assertion under the key the original would carry; a declinable request records nothing |
| Blocker another party can write | A participant naming a competitor's acquirer identifier to block its payment | Require the key to name the sender as the party entitled to send that message |
| Required distinction with no carrier | Five distinct codes, one scheme-assigned two-character field | Name the carrier per rail, which values are the standard's, and the fallback |
| Rule the named rail cannot execute | "Name the rate source" on a rail with no such field | Check the rule's nouns against each rail's fields and messages |
| Two gates, no stated order | Staleness rejecting the verbatim retry the record should have answered | Name which check runs first and test the message both would claim |
| Step asserts behaviour no rule states | A certificate-binding test, and a readiness row citing it, with no requirement behind either | Name the clause each step verifies; write the rule or delete the test |
| Rollout contradicts its own rules | Four artefacts published, six required; FX enabled after the pilot began | Derive the rollout from the artefacts; order a capability after its control |
| Borrowed term with no gloss | "The trusted set", "the degraded caps", "a phase" used with no definition | One glossary paragraph: term, meaning, owning rule |
| Proposal adopted, credited to the wrong decider | A compliance lead's proposal recorded as a sponsor decision | Credit the author, mark the adoption, and name the forum still to ratify |
| Rule names an interaction with no message | "Resolve it by querying with the business key" and no query message | Find the message for every query, notify or resend a rule names |
| One field, two duties | The original's processing code and the service's own in the same field | List each field's required values; a copied element and a selector cannot share one |
| Key with no consumer | A status request given "its own key", never read by any rule | Name the rule that reads each key; a key with no reader is a correlation reference |
| State described, answer undefined | "Answered against that record" with three possible outcomes and no code | Write the answer as a code and an effect, or it is not yet a rule |
| Parameter valid per scheme, artefact per version | A code "unassigned in the declared scheme", published once per rail version | Ask in which scope a value must be legal, and whether the artefact is scoped the same |
| Self-declared authority | "A forwarder may name the acquirer it forwards for", with no recorded binding | Name the record that holds each entitlement; a check the message supplies is empty |
| One rule, two dispositions | "Terminal until the record lapses" and "recoverable" in one rule | Read each rule's sentences as dispositions; one event has one |
| Remedy the message type never performs | "Resend after the commit" for an advice the acquirer never retries | Name the message type for every remedy and ask whether it retries |
| Exemption that swallows more than intended | "Exempt from this check" where the check also covers the size limit | List the checks the exempted rule contains; exempt the one, not the rule |
| Answer that leaks existence | A refusal for one key and "unknown" for another | Compare "not yours" with "not there", on the wire as well as in words |
| Answer superseded with no reporting path | An acceptance followed by a refusal at commit, never reported | For every reported state, name the message that supersedes it |
| Atomicity unstated between a check and its record | Read "has it committed", then write the record, in one sentence | Name the transaction for every read-then-write rule |
| Bare id where a foreign rule was meant | "(R11)" meaning the access design's R11, resolving to the local FX rule | Ask which document owns each rule; qualify every foreign id |
| One remedy for several message types | "Applied as a return" covering a return, a reversal and a cancellation | Write the consequence per message type and test one step per branch |
| Direction asymmetry on an interaction | A network-originated push with no key, identity, integrity, or delivery path | Check every originated message for the five properties the inbound rules assume |
| Two services sharing one message definition | An unsolicited report sharing `pacs.002` with every ordinary answer | Require the service identifier to be unique, and name the discriminator |
| Steps that assert one thing twice | Two steps withholding the same acknowledgement | Name the assertion no other step makes, or merge |
| Stale citation after a spine renumber | Every id resolves; a readiness cell cites the capacity rule for a custody inspection | Build the map, assert a bijection, read each reference at its target |
| Figure label from an older numbering | A "settled" node labelled with the rule that governs rail parity | Relabel by what each node does; rebuild; rewrite the caption to what is drawn |
| Doubled target path | `…scope.mdscope.md#r7` from a greedy rebuild | Capture the directory, append the filename once, assert it appears once |
| Renumber makes a rule cite itself | "renews under R18" inside R18 after two applications of the map | Scan rule bodies for their own number; map bodies once at most |
| Regroup restores a deleted sentence | A duplicate exception returns wearing the new numbers | Diff the spine against your last snapshot after any external edit |
| Split treated as a renumber | One rule becomes three; a mechanical map sends every old citation to the first of them | Name the shift with an explicit map and re-point the split rule's citations by content |
| A branch test with an unstated relation | Steps exercise a band between two limits and no rule says which is larger | Find the relation that makes each band reachable; then look for an invariant that closes a branch (class 123) |
| Two attributions in one clause | "At the rate that rule requires, with the rate R32 requires" — two owners, one unparsable claim | Read it aloud; one owner per clause (class 124) |
| Gate clause the owning rule lacks | A gate requires a clause that exists only in the other document's running text | Quote the sentence in the owning rule, or record the clause as open (class 125) |
| New rule with no decision or risk row | A precedence rule or convention arrives with no alternative recorded and no failure named | Ask which decision chose it and which risk row names its failure (class 126) |
| Detection naming a step that does not perform it | A risk row cites the step that checks presence for a claim about a match | Read the step as an instruction and ask what it prints when the risk fires (class 127) |
| Recovery instruction holding a lapsed value | A rollback says to hold a limit that expires, or that exists only in another state | Ask in which state each named parameter exists, and whether the trigger can fire outside it (class 128) |
| Self-referential definition | Terms defines a term by pointing at the Terms paragraph that defines it | Follow the pointer; a cycle is a definition nobody can resolve (class 129) |
| Change request whose rule moved | A gate and its `CR-` id name the rule's old number after a sibling regroup | Re-read every gate row after a regroup and confirm all clauses are still there (class 130) |


## Repair order pitfalls

- **Multi-edit calls are atomic.** One mismatched anchor aborts the whole batch. Grep the real text order first; never assemble a batch from memory.
- **A bare foreign id always resolves.** Writing another design's rule as this document's id — "(R11)" for the access design's R11 — produces a citation that passes every audit and points at an unrelated local rule. Qualify every foreign rule with its code (class 112).
- **A step that enumerates rules goes stale; a step that says "every" cannot be audited.** Both failed in one document: a list of rule ids omitted three refusals after the third rule was added, and the paraphrase that replaced it stopped being checkable. Enumerate, and re-derive the list from the rules at every round rather than editing it.
- **A programmatic replace without an asserted count silently does nothing.** A scripted edit anchored on text that a previous renumbering moved will replace zero occurrences and report success, and the missing paragraph is invisible until a reviewer asks for the step that should have tested it. Assert a count of exactly one before every replacement, whether the tool is an edit call or a script.
- **A test can be the only statement of the rule it proves.** A step checking a behaviour that no requirement carries passes every audit and reads as evidence. When a readiness row cites such a step, the lens is citing nothing (class 96).
- **Renumbering is a two-pass job.** After splitting or inserting a requirement, immediately re-audit citations and figures; the failure surfaces in a caption three docs away.
- **Regenerating a derived section wipes any text you added.** Anything generated (dependency lists, indexes) cannot carry a convention sentence; put such sentences in the body.
- **A generated register reports counts, not truth.** Audit against the requirements themselves.
- **Fix the figure or the caption, not both by guess.** If the drawing is stale, redraw it; a caption that describes a figure it no longer matches is worse than either alone.
- **A citation checker that greps `R\d+` will misread `DOC-Rn`.** Putting a foreign requirement id inside a verification step makes the project lint report a requirement that does not exist in that document. Cite cross-document rules by name in steps, and keep the coded id in the requirement body.
- **A relation between two parameters is a rule, and its absence is invisible.** A decision table with a band needs the relation that makes the band non-empty; a branch the steps exercise needs a rule that keeps it reachable. Two rounds of one document got this wrong in both directions — first an invariant that made a branch unreachable, then its removal, which left the branch contingent on provisioning nobody had required. State the relation, pick the direction deliberately, and test the recorded values against it (class 123).
- **Cite the rule by name beside its number.** `[DOC-R4, the access layer's duplicate rule](./access.md#r4)` survives a regroup badly but reads badly only once; a bare `DOC-R4` survives a regroup silently while pointing at a different rule. Gate rows, figure captions and cross-document citations all carry the name, so the next renumbering is visible to whoever reads it rather than only to whoever runs the census (class 117).
- **A readiness cell's choice is judgement; its consistency is mechanical.** Nobody can derive which steps a lens needs, so keep that decision, but check the mechanics every round: every step cited somewhere, every rule asserted by a step, each list ascending, and — with a `lens.json` mapping lens to rules — no cell citing a step whose tags belong to another lens. `scripts/gen_readiness.py <doc> [--map lens.json] [--emit-map]` does exactly that and exits non-zero on drift; `--emit-map` bootstraps the map from the cells you already trust. The reviewer who asked for generation was right about the goal and slightly wrong about the mechanism: derivation cannot decide a lens, but it can prove the table has not drifted.
- **The paragraph that introduced a rule is the last place its claim is corrected.** An opening that defines the design's vocabulary restates every rule that later carries a facet of it, in the vocabulary of whichever rail the author had in mind. When one facet changes, the definition survives: no id is cited there, and the nouns differ enough that the corrected rule's own words do not match. Read the document's first three paragraphs against the rules they summarise after any round that touches a definition.
- **A risk row's detection is a claim about a step, not about a wish.** "Compared at review" and "confirmed by step N" are cheap sentences; the step has to perform that comparison. When you add a mitigation, extend the step in the same pass and make the row describe what the step now prints (class 127).
- **No check here catches a stale test, and vocabulary overlap is not a proxy for it.** A step written against the old shape of a rule shares almost every content word with the new shape, because the topic is identical, so a similarity score cannot separate them. The only reliable method is a diff: when a requirement changes shape, diff its text against the previous version and re-read every step that cites it. Do not build a similarity check and trust it.
- **The taxonomy describes what reviews find, not what edits create.** Every miss in a long run was introduced by a fix: a replaced test, a qualifier added in one place, a derivation without its domain, a correction applied to one of three occurrences. Diagnose a missed defect by asking which edit created it, then read the matching playbook above. Adding a class does not prevent the next one, changing the edit discipline does.
- **A citation audit cannot tell you a clause belongs where you put it.** Every mechanical check in this skill proves an id exists and that a step points at it. None of them can see that the sentence you appended is about a different subject, or that the step still asserts a rule you deleted last round. Those two need the re-read steps, and they are the ones that survive to the next review round.
- **A regex edit on a table row can duplicate the label it appends after.** Appending a value after a cell's leading text produced two readiness rows that read "Verification steps 13, Verification steps 6, 7 and 8". The cell count audit passed, because the count was right. Re-read any row a script touched.
- **Inserting one verification step is a document-wide edit.** Every later step number moves, and the narrative tables that cite them go stale silently. Renumber, then re-derive the references, then re-read the tables that quote them.
- **A slice insert invalidates the assertions after it.** When a script inserts steps and then asserts on later steps, assert on the later steps before the insert, or the shifted indices break the assertions. Move table rows by prefix match, not by exact index on truncated row text.
- **An assertion counter can read the refusal's own payload as a continuation.** A step that refuses and returns a `retry-after` looks like refusal-plus-continuation to a keyword heuristic, and it is not: the delay is what the refusal carries. The script excludes `retry-after`; when you meet a refusal flag whose only continuation marker is a payload word, reject it in the report rather than splitting a step that has one assertion.
- **A coverage advisory can be a parser artifact.** A readiness auditor that reads a fixed window past the word "steps" truncates long lens enumerations and reports steps as uncovered. Compute the union of the lens lists against the full step list before re-editing cells; a long cell is not a missing citation.
- **A document that grows by interaction is failing structurally.** A contract that began at two pages reached thirty-six rules and eighty-odd steps, with most of the growth concentrated in one service added to satisfy one sentence. Each round's findings were correct and each fix was correct, and the document got harder to approve every time. Round count is not the only measure of health; the share of rules that exist to reconcile two other rules is the better one. When that share climbs, the answer is a scope decision, not another fix.
- **A renumbering preserves the citation count and permutes the citations.** A set with 161 references in running text still has 161 of them after a regroup, and every one now points at a different rule. Count-preservation is the reason this defect survives review: the audit reports zero unresolved ids, and the reader who follows a link finds a real rule that answers a different question. Align by mapping, then read the ones the map could not decide.
- **A greedy URL rebuild doubles the target filename.** Rebuilding `[DOC-R7](../scope.md#r7)` from a regex that captures `[^)#]*scope\.md` captures the filename as part of the path when the pattern backtracks, producing `…scope.mdscope.md#r7`. It renders as a dead link and passes a display-versus-anchor check. Capture the directory, put the filename back once, and assert the doubled form appears nowhere afterwards.
- **A mechanical renumber turns a cross-reference into a self-reference.** A rule that says "renews under R3" is fine until the renumber makes it R18 and R18 is itself. No gate notices, because the id exists and the sentence is grammatical. Scan the requirement bodies for a rule citing its own number after any renumber.
- **Figure labels are older than the numbering they appear to share.** Labels are authored when the figure is drawn, and a document that has been renumbered four times since carries labels that mapped correctly three renumbers ago. A mechanical pass then lands a label on a live rule that is wrong: a "committed" node labelled `R5` becomes `R10`, "both rails must produce the same payment", which the drawing does not show. Relabel figures **by what each node does** in the current numbering and rewrite the caption to the labels actually drawn; do not map them.
- **A transformer must not write outside the tree it was given.** A remap tool run against a copy of the design set, with the spine path pointing at the live tree, wrote the mapped text back to the live file: one extra application of the map, invisible in the diff of a single citation and fatal to the numbering. Bound every writer to `--design-dir`, assert the write path is inside it, and prefer a dry run whose printed changes you have read.
- **A regroup can paste back a sentence a previous round deleted.** The author of a renumber works from their own copy, which is older than the last review's fixes, so a duplicate exception or a removed no-op returns with the new numbering applied to it and looks freshly reviewed. After any external edit of the spine, diff it against your last snapshot and disposition every returning line before trusting the round.
- **A tool that finds a section by its heading must survive sub-headings.** Grouping a 137-step verification plan under thirteen `###` headings made three audit scripts count zero steps: each cleared its "inside the plan" flag on any heading, so every requirement was reported uncited and the assertion counter saw no steps. The document was right and the gate went quiet. When you regroup a section, run every script before and after and compare the counts it prints, not only its verdict.
- **A verification plan's groups drift while the audits stay green.** Every step keeps a tag and every rule keeps a step, so nothing fails; but the titles were authored before the steps moved, and a reader hunting the tests of a rule group finds them scattered. Group the plan on the requirement groups themselves, in their order and under their titles, renumber, and remap the four step citations in one pass: references inside step text, prose in risk and gate rows, readiness step lists, and the matrix. Compare the step texts against the pre-round snapshot as a multiset, so a renumber cannot quietly rewrite a step. (Class 131.)
- **A gate whose parser was written for a format the set no longer uses reports the same line for every item, and the line reads like an instruction.** The wire tool matched the pre-regroup requirement form (`- **R1.** rule`), so after every document moved to an `###### R1` heading it printed *"(UNRESOLVED: run audit_citations.py first)"* beside all 277 wires for many rounds; read as a caveat rather than a finding, it passed as green. Repair the parser, then check the tool prints a verdict: a missing target, or the target's text. Run every script against one known-good and one deliberately broken input after any change to the set's conventions.
- **A gate that greps for a prefix the tool never prints has never run.** A whole-set lint wrapped as `check_design.py "$f" | grep -c "^ERROR"` reported "0 failures" for many rounds while the tool printed an `Errors (N)` heading and `  - ` bullets, never an ERROR line; a broken relative path passed every round and was caught by a different tool. Use the tool's exit code, and break the gate once on purpose to see it fail, because a check you have never seen fail is a check you cannot claim.
- **A citation typed from memory is not covered by the last regroup.** The realignment pass verifies the references that existed when it ran. One added in a later review round, recalled from the pre-regroup numbering, resolves to a live rule that answers a different question: a citation to the ledger's write-authorisation rule stayed on the number that rule had before the ledger was regrouped. Run the census with `--since <pre-round tree>` at the start of every round and read each new citation at its target; the list is a handful by construction, and it is the only mechanical way to see what the last pass could not.
- **Vocabulary overlap ranks a citation for reading; it cannot verdict it.** On a set of 136 citations the wrong-rule reference scored 0.08 and the corrected one 0.11, so the score separates neither, and a top-ten list missed the error at rank fifty. Order the reading by it, read the tail, and never conclude from it.
- **A round report drifts like the document it reports on.** A report written from the edit plan quotes the step map you intended, not the one the edits produced. Re-derive the report's counts and maps from the file after the last edit.

## Verification

Before reporting a round complete:

- Every document passes its own lint or gate, whole set, not only the edited file.
- `audit_citations.py` reports zero unresolved ids, and every low-overlap citation has been read.
- `audit_figures.py` reports zero mismatches, and any figure whose underlying text changed has been re-derived and re-exported.
- `audit_readiness_refs.py` reports every evidence table's step reference resolving to a real step, and no step number quoted that no longer exists. It proves existence only: read each cited step and confirm it is the step that lens actually needs.
- Its coverage line is read, not obeyed: every step that no evidence table cites has been looked at, and is either mapped to a lens or confirmed redundant. A test nobody is waiting for is the hole through which a rule loses its evidence, which is how a replaced step survived a round.
- The top risk row and the design's headline failure each map to a drill, and every automatic containment states a detection bound as a number of intervals rather than "on detection".
- Every claim about an external paper, standard or platform has been searched in that source, and any claim that failed the search is attributed to the design instead.
- Every requirement edited this round has been read alone, and every step citing it has been re-read, not merely re-checked for a live id.
- `audit_tables.py` reports zero malformed tables, and every edited row has been read against its headers and its introducing sentence.
- `audit_stacking.py` has been read, and the writing rules hold: no sentence carries a second relative clause on one noun, no requirement or step carries more than one obligation, and no consequence reads as a rule.
- For every corrected claim, the effect words of the old claim no longer appear anywhere in the document.
- Every threshold is stated against the configuration in force, and any threshold on a set whose size changes is recomputed per size.
- Every cross-document citation has been read at the target for the specific sub-claim, and every rule stated in more than one document has one named owner.
- Every scope-shaped claim — class, figure, cap, owner, deadline, pause — either cites the scope rule that states it or drops the attribution, and every document↔scope wire has been read in both directions.
- Every fallback and control names the party that operates it, and says when it becomes independent if it is not. Every limit names who produces its input, and every check names what it does when it cannot run.
- Every waiting state has an exit bound, every stop state has a named release with its actor and evidence, and no unit wears two names.
- No rule lives only in the running text, and every enumerated set in a rule is tested member by member or the reason it need not be is stated.
- No requirement is gated by an open question that is decided after the approval, or approval is stated as conditional on it.
- Every threshold in the document names its population, and no noun carrying a number is countable two ways without the requirement saying which count it means.
- Generated artefacts are regenerated after the last content edit.
- Before submission, the operation-state matrix has no empty cells: every operation against every gating state names its winner, the suspended duty's continuation, and the clock that owns each reserved quantity.
- Every permissive rule has been read alone and carries its own carve-outs; every state-table verdict narrows a requirement that exists; every assertion in every step cites the rule that owns it, and the heaviest steps have been read against the assertion counter.
- Every readiness row names an owner action, every lens cites only the steps that exercise its concern, and the union of all lenses covers every step.
- Every cross-document wire has been read at its target and its confirming sentence quoted in the round report.
- Every band, middle case or overlap that a step exercises has a stated relation that makes it reachable, and a step checks the recorded values against that relation.
- Every gate clause has been read in the owning rule, and any clause that lives only in that document's running text is recorded as open rather than assumed.
- Every risk row's detection names a step that performs that check, and every recovery instruction names the value that exists in the state it will run in.
- `gen_readiness.py` reports zero problems for the edited document: every step cited by a lens, every rule asserted by a step, every cell list ascending, and no cell citing a step whose tags belong to another lens.
- Every definitional pointer resolves to a rule or to text above it, and none returns to its own origin.
- The reply lists each finding as accepted, rejected-with-citation, or reframed, and names unrequested changes.
- `audit_scope_align.py` reports zero issues after any renumbering: no self-reference, no bare spine reference resolving to no rule, no coded citation whose display and anchor disagree, no doubled target path, every rule asserted by a step, and no figure drawing a number the spine does not have.
- Every figure whose labels were touched has been rebuilt and re-exported, and its caption lists the labels that are actually drawn, not the ones the map produced.
- The spine was diffed against the pre-regroup snapshot, and every line that came back from an older copy is either re-applied deliberately or removed again.
- The round report's own numbers are re-derived from the file after the last edit, not from the edit plan. Step counts, step maps and requirement counts drift exactly like the citations do.
