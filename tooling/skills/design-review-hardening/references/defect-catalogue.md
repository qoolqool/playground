# Defect catalogue

One hundred and twenty-two classes. Each entry gives the smell, a real instance from a production design set, the check, and the fix shape. Read the check column as the thing to run, not the thing to remember.

Classes 70 to 82 come from the last two review rounds of a fifteen-round hardening run, and they share a signature: none of them is a wrong rule. Every one is a right rule stated in the wrong place, at the wrong aggregation, with the wrong citation, or untested against the states it lives among. They are the defects a pre-review sweep exists to catch.

---

## 1. Untested claim

**Smell.** A requirement is added during a review round; the verification plan is not touched.

**Instance.** A new rule required detection of coordinated misbehaviour by a party. The drill existed in the rollout list, so the change "looked wired". The verification plan had no step for it, so the rule could not pass or fail.

**Check.** For every requirement id, grep the verification plan. Any id that appears nowhere is untested. Make this mechanical; it is the single highest-yield check on a design doc.

**Fix.** One step per consequence, phrased so it can fail: what is injected, what is observed, what must not happen.

---

## 2. No-op consequence

**Smell.** A rule mandates an action that another rule has already excluded.

**Instance.** At launch, real-time settlement above a value cap was already withheld. A later rule required that, on detection, the system "halt real-time settlement above the cap" — an action with no observable effect. The real consequence had to be to halt *all* real-time settlement, above and below the cap.

**Check.** For each mandated action, ask: in the state this rule fires from, is the action already true? If yes, the rule is decorative and its test will pass vacuously.

**Fix.** Move the consequence to the boundary the rule actually shifts, and write the test against that boundary.

---

## 3. Compound requirement

**Smell.** One numbered requirement carries three to five obligations, usually joined by "and", across several lines.

**Instance.** A single requirement carried: failover preserves quorum, the standby holds no signing capability, it signs nothing before resynchronisation, key material stays in the boundary, and no two instances are active. Reviewers asked for it to be split twice.

**Check.** Try to write one failing test for the requirement. If the test needs "and" to cover it, the requirement is compound.

**Fix.** Split so each clause can fail alone, then chase the renumbering: verification steps, decision rows, captions, and citations from other documents.

---

## 4. Two sources of truth

**Smell.** The same configuration described in a section, a decision table, a rollout list and an open question, with different content.

**Instance.** A launch topology of three operator nodes plus one supervisor was introduced in a new section while the decision rows, readiness rows, rollout steps and open questions still described four nodes on participant premises. The document described two topologies for two rounds.

**Check.** Grep the distinctive nouns of the configuration (node counts, placements, party names) across the whole document. Any hit that disagrees with the normative section is a second source of truth.

**Fix.** One normative description. Everything else points at it in one clause. Decision rows state the choice, not the mechanism.

---

## 5. Arithmetic that does not close

**Smell.** Two figures where one depends on the other, computed once and never reconciled.

**Instances.**
- A fence lease equal to the restore objective: the standby cannot sign until the lease expires *and* it resynchronises, so restoration must exceed the lease. Correct form: a lease shorter than the objective.
- A three-node Byzantine set claimed to need unanimity. With `⌈(n+f+1)/2⌉`, n=3 gives f=0 and a quorum of two: one loss is survivable, but a single lying node can reach quorum with one honest node. The real reason to withhold real-time at three is lost safety, not lost liveness.
- A detection bound and an escalation bound both called "the stated bound", leaving a gap between a two-minute objective and a fifteen-minute halt in which nothing happens.

**Check.** Write each figure next to the figure it constrains and recompute. Where a rule says "within X of Y", ask whether X and Y can be equal, and whether the interval between two bounds is covered by a rule.

**Fix.** Recompute from the rule, state both figures explicitly rather than by reference, and name what covers the gap — usually an alarm and escalation at the first bound.

---

## 6. Silent gap

**Smell.** A state exists in which no rule says who acts.

**Instance.** A bootstrap mode in which the operator runs the entire ordering service. The protection of the whole design rested on an independent observer's detection, and in bootstrap there is no independent observer — nobody had written down what happens to real-time settlement for that period.

**Check.** Enumerate modes, states and transitions. For each, ask: who detects, who decides, what is withdrawn. The gap is the state nobody wrote a sentence about.

**Fix.** A rule for the gap, plus a recorded-decision content requirement so the decision cannot omit it.

---

## 7. Unstated prerequisite

**Smell.** A rule assumes a noun that the document never establishes.

**Instance.** A standby was required, in a location nobody had said exists. If the supervisor controls only one location, the requirement is unmeetable and the document fails its own rule.

**Check.** For every noun in a requirement, ask where it is established. If nowhere, the requirement is conditional and must say so.

**Fix.** Write the exception into the requirement ("unless the recorded decision says otherwise, in which case X is the only protection"), and open the question that decides it. This is better than a soft "where available", which nobody can test.

---

## 8. Reference drift

**Smell.** Step numbers, requirement ids, caption ids or dependency edges that were correct two rounds ago.

**Instances.** A caption citing R12 in a document with eleven requirements. A readiness row pointing at "steps 6 and 7" after rollout renumbering made them 7 and 8. Figure cards citing requirement ids whose meaning changed when a requirement was split.

**Check.** `scripts/audit_citations.py` and `scripts/audit_figures.py`. Never by memory, never by reading.

**Fix.** Fix at the source (the number that changed), then re-audit. When a requirement splits, every artifact quoting it needs review, not just the docs.

---

## 9. Wrong-threat test

**Smell.** A test that exercises a milder version of the risk than the rule addresses.

**Instance.** A requirement existed because one party could hold a quorum and misbehave coherently. The drill made "one node" misbehave — the case the set already tolerates. It proved nothing about the rule.

**Check.** For each test, restate the rule's threat model and ask whether the injection matches it in scale and in kind. "A node failed" is not "a party lied".

**Fix.** Redo the injection at the scale the rule exists for, and keep a control injection for the case that must *not* trigger (a partition that must not be reported as misbehaviour).

---

## 10. Ownership of a figure

**Smell.** A number is confirmed by a forum whose incentive is different from the number's purpose.

**Instance.** Corridor value caps were confirmed at a capacity review — a performance forum — after they had become the launch-era limit on what one party could order alone. They are risk limits, so the sponsor and the asset risk owner confirm them; the capacity review keeps the throughput constants.

**Check.** For each confirmed figure, ask what happens if it is set too high, and whether the confirming forum bears that consequence.

**Fix.** Assign each figure to the forum that owns its consequence. Split the step so both owners are visible.

---

## 11. Scope after transition

**Smell.** A rule is written for one configuration but states no scope, so it silently dies or silently persists.

**Instance.** A halt rule reasoned from "the operator holds three of the four nodes". Once four independent parties hold the set, that premise is gone — but the detection and escalation rules still apply.

**Check.** For each rule, ask which configuration it assumes and what happens to it afterwards. Say it in the requirement, not in the running text.

**Fix.** Add the scope to the requirement ("while the set is concentrated") or an explicit survival clause ("applies wherever the detector is raised"). Watch for lifting conditions that name a decision that gets retired — a halt lifted "by decision X" strands the rule when X expires; lift by the governance body instead.

---

## 12. Table contradicts text

**Smell.** A decision row picks one option; the requirement leaves the choice open, or vice versa.

**Instance.** A rule allowed "halt or a reduced cap, as the decision states" while the decision row fixed the halt. Both were defensible alone; together they were inconsistent.

**Check.** Cross-read every decision, risk and readiness row against the requirement it refers to. Disagreement is usually a leftover from an earlier draft of the rule.

**Fix.** Decide, then make both say the same thing, including the rejected alternative, which belongs in the table and not in the requirement.

---

## 13. Undeclared dependency

**Smell.** One document defers mechanisms to another without a dependency edge, or the edge exists but the reverse list does not.

**Instance.** A scope document cited nine requirements from an ordering design that appeared only under "Required by".

**Check.** Derive the dependency list mechanically from the citations in the body. Any cited document not in the list is undeclared.

**Fix.** Declare the edge. Where two documents legitimately cite each other, add one sentence stating that cross-citation is mutual by design — generated dependency sections cannot carry that sentence, so it goes in the body.

---

## 14. Vocabulary leak

**Smell.** A document set claims vendor neutrality while one document's vocabulary gives the platform away.

**Instance.** A measured count: 41 uses of "orderer", 26 of "endorsement", 21 of "namespace" outside the one document that owned the platform. The word "Fabric" appeared ten times and never meant the ledger.

**Check.** Term census per document against the declared neutrality position. High counts in cross-cutting docs are the leak.

**Fix.** Name the platform once, in the document that owns the mechanism, with a glossary; genericise everywhere else (proposer, validating node, ledger partition). Keep the name out of requirement statements that claim to state outcomes.

---

## 15. Stale figure

**Smell.** The text changed; the drawing, its caption, or its embedded cards did not.

**Instance.** A quorum figure still showed four nodes on participant premises after the launch configuration became three operator nodes plus a supervisor, and its caption still asserted the old claim. Separately, a card cited a requirement id that no longer existed.

**Check.** `scripts/audit_figures.py`, plus a rule: any change to placement, counts, phases or requirement ids triggers a figure review, not just a caption review.

**Fix.** Re-derive the drawing from the current text, re-run its gates, re-export, then update the caption and the cards together.

---

## 16. Style defects the set bans

**Smell.** A style rule the set enforces elsewhere, applied to nothing in the new paragraph.

**Instances.** Semicolons and colons used as clause joiners; em dashes; spelling drift within one requirement ("enrolment" and "enrollment"); duplicated citations of the same requirement in one sentence; time-relative wording ("currently") that will go stale.

**Check.** Lint or grep per house rule, run on every edited file, including one-line edits.

**Fix.** Rewrite as separate sentences. Structural colons in titles, code lines and label lists are not running text.

---

## 17. Best-case bound

**Smell.** A latency, error or tolerance budget is quoted as if the intervening terms were zero.

**Instance.** A design said an endorser would accept a supplied time "at most 2W away from another endorser's clock". That holds only if the honest clock skew is zero. In general the distance is W + δ, and the two endorsers can disagree outright if δ approaches W. Separately it said the committed timestamp was "at most W off real time", when a faulty orderer may move a block time a full W from a supplied time that was already up to W off, making it 2W plus the orderer's own error.

**Check.** Write the derivation with every term. Then read the text and list which terms it treats as zero, and whether the document anywhere establishes that they are.

**Fix.** State the full expression once, as a named figure the requirements can reference, and let the goal quote that figure rather than the parameter.

---

## 18. Parameter at its own limit

**Smell.** A tuning value is set equal to the limit it has to remain comfortably inside.

**Instance.** The timestamp window W was proposed as "the shortest hold duration used in any corridor". But the end-to-end error is 2W, so a hold could be released instantly or stretched to nearly twice its intended life, which is the discretionary release the same paragraph set out to prevent.

**Check.** Multiply the parameter by the number of times it appears in the chain, and compare that product with the limit. Express the limit as a fraction of the band, not as the band.

**Fix.** Derive the parameter: subtract the fixed error terms from the narrowest band, halve what remains, and use the smaller of that and the operational preference.

---

## 19. Guarantee vs recorded configuration

**Smell.** A requirement promises a safety property the deployment as recorded cannot have.

**Instance.** A ledger requirement said ordering "must tolerate one Byzantine faulty node among four members while those members are independently operated". The launch configuration gives one party three of the four nodes, so that party alone holds a quorum and the guarantee does not apply to it. The requirement was true of the target and false of the deployment, and the verification step for it passed at launch while the property was absent.

**Check.** For each guarantee, write the configuration it needs beside the configuration the document records. Where they differ, the requirement needs an exception clause and the deficient state needs its own stated protection.

**Fix.** Add the exception to the requirement, add a risk row for the missing protection, correct any table that describes the target as though it were the launch state, and scope the test: say which configuration the test proves.

---

## 20. Behaviour stated three ways

**Smell.** One state machine described in the requirement, in the running text and in an open question, each with a different outcome.

**Instance.** Degraded ordering was "capped real time" in two requirements, "a recorded period of reduced fault tolerance with a compensating control" in the running text, and "real time stops, net only" in the exit open question. A reader could not tell whether the caps were automatic or needed a decision.

**Check.** Grep the mode word across the document and put the three statements side by side. Decide which is normative, then make the other two point at it.

**Fix.** One requirement carries the behaviour and the resume condition. The running text explains it. The open question keeps only the choice that is genuinely open, and names the rule it would change.

---

## 21. Unverified attribution

**Smell.** The document asserts what a cited paper, standard or platform says, and nobody checked.

**Instances.** A design said the ITU Digital Currency Global Initiative builds its reference architecture on a cited model, and that the model's accounting categories are "balance-based" and "event-based". Retrieving the paper: it names neither the ITU nor those categories. One claim was decorative; the other was load-bearing, because a requirement depended on the distinction.

**Check.** Fetch the source and search it for the claim. Treat any claim that a requirement rests on as requiring a quotation, not a recollection.

**Fix.** Delete or replace the unsupported sentence. If the distinction still matters, attribute it to the design itself, which is honest and costs nothing.

---

## 22. Looser than the rule it defers to

**Smell.** A document defers a mechanism to another document, then states a weaker bound for the same thing.

**Instance.** One design allowed a custodian attestation "no older than twenty-four hours". The design it defers to requires the attestation to stay valid to the settlement cut-off. A fresh attestation can still expire before a cut-off later the same day, so the local rule admitted obligations the governing rule forbids.

**Check.** For each deferral, put the two bounds side by side numerically. The citing document may be stricter or silent, never looser.

**Fix.** Carry both conditions locally, or drop the local bound and cite the governing one.

---

## 23. Enumeration missing a field

**Smell.** A rule requires a declaration with named fields; the document that implements the declaration lists fewer fields.

**Instance.** A scope requirement demanded that every foreign-ledger connection declare its interoperability model. The adapter capability list named finality depth, address format, asset identifier and reorganisation history, but not the interoperability model, so the conformance test had nothing to read.

**Check.** Diff the citing requirement's enumerated list against the implementing list. Every field named upstream must appear downstream.

**Fix.** Add the field to the implementing document, its capability table and the test that reads it.

---

## 24. Platform vocabulary the platform lacks

**Smell.** A mechanism noun borrowed from another platform's model, used to describe behaviour this platform does not have.

**Instance.** A ledger upgrade was said to change "gas bounds", on a platform with no gas metering, while the requirement said "cost bounds" for the same thing.

**Check.** For each mechanism noun, confirm the named platform implements it, and use one term for one thing across the set.

**Fix.** Replace with the term the platform actually has, or describe the observable outcome instead of the mechanism.

---

## 25. Non-claim contradicted later

**Smell.** A document states what it deliberately does not decide, then decides it.

**Instance.** A governance paragraph said the design "does not invent the quorum" for contract upgrades, and a later open question proposed two thirds.

**Check.** Grep the non-claims, the goals and the out-of-scope list, then read the whole document asking whether anything later violates them.

**Fix.** Frame the later proposal as an input to the body that owns the decision, and say so in both places.
---

## 26. Misfiled clause

**Smell.** A fix lands on the requirement that looked nearest in the list rather than the one whose subject it shares.

**Instance.** A reviewer asked for a detection-latency bound on the supply invariant. The clause was appended to the submission-rights requirement instead, because that was the last requirement edited in the same file. The sentence read perfectly well in place, and the diff looked like a fix. Meanwhile the requirement that needed the bound was unchanged and the requirement that received it now carried an unrelated obligation.

**Check.** After appending, read the amended requirement alone, stripped of its neighbours, and ask whether every clause describes the same subject. If one clause could be deleted and leave a complete requirement, it belonged somewhere else.

**Fix.** Move it. Then confirm the receiving requirement still reads as one thought, and that every step citing it still tests what it now says.

---

## 27. Mutually blocking rules

**Smell.** One rule forbids an action that another rule requires in the same state.

**Instance.** A membership-change rule said a change "must not begin while the set is below its tolerated faults". A degraded-ordering rule required that a revoked or failed orderer "must be removed by a recorded decision naming its replacement and its deadline". A revoked node makes the set degraded, so the removal the second rule demands was forbidden by the first. Each rule was defensible alone.

**Check.** For every prohibition you write, search the set for a mandate of the same action in the same state. Prohibitions and mandates are usually written in different documents, months apart, by people solving different problems.

**Fix.** Give the prohibition the exception rather than weakening the mandate, and state the margin the exception leaves. In the instance, removing a node that is already down reduces the member count without reducing the live count, and the set then runs with no spare margin until the replacement synchronises.

---

## 28. Fix violates a neighbouring invariant

**Smell.** A mechanism added to satisfy one rule breaks a global constraint stated elsewhere.

**Instance.** A privacy rule required the contract to salt a hash per transaction. The document also forbids contract execution from reading a random source, because contracts must be deterministic. A per-transaction random salt therefore could not exist, and the phrase "material the collection holds" did not say how it would be derived. The fix satisfied the privacy rule and contradicted the determinism rule.

**Check.** Keep the document's invariants as a list, the way you keep its requirements: deterministic execution, no outbound call, no third-party code, no key at rest, no random source. Test every new mechanism against that list before writing it down.

**Fix.** Choose a route that satisfies both. There, deriving the salt from a collection secret and the transaction identifier is deterministic, unique per transaction, and testable.

---

## 29. Stale test

**Smell.** A verification step still tests the previous version of a rule, and still cites the right id.

**Instance.** A degraded-ordering rule was rewritten so the caps engage automatically. The step that cited it still read "without a recorded reduced-fault decision", a concept the rewrite deleted, and still spoke of one cap where the rule now has two.

**Check.** A citation audit proves the step points at a live requirement. It cannot see that the step describes the rule as it used to be. When a requirement changes shape, re-read every step that cites it, in full.

**Fix.** Rewrite the step against the current text, and check whether the change adds a branch the step must now cover, such as the new exception.

---

## 30. Claim borrowed from another document

**Smell.** A row in a decision, risk or readiness table asserts behaviour this document does not own, with no citation.

**Instance.** A risk row's containment column claimed that real-time above the cap is withheld at launch and that a detection halts all real-time. Both are true, both live in the production scope, and neither appears in any requirement of the document whose risk table carried them. A reader checking the claim locally finds nothing.

**Check.** For every behavioural claim in a table, ask which requirement states it. If the answer is in another document, cite that document's rule in the cell.

**Fix.** Cite, or move the claim to the document that owns it. A table is where readers look for the summary, so it is the worst place to assert something unowned.
---

## 31. Test coverage regression

**Smell.** A verification step is rewritten to test something new, and the clause it used to test is now tested by nothing.

**Instance.** A step existed to prove that a replacement is admitted and synchronised before the departing node loses its vote. A later round needed a test for the degraded-set caps, and the step was rewritten in place to be that test, duplicating another step almost line for line. The plan still had twenty-seven steps, every requirement was still cited, and the rule's central sentence now had no test at all. Only an external reader noticed.

**Check.** A citation audit is blind to this, because the id survives. Before deleting any step text, write down which clauses it uniquely covers. After the edit, confirm each of those clauses has a test somewhere.

**Fix.** Add the new test alongside, rename or repurpose the old one only once you can name what it no longer needs to cover. Coverage is monotonic across a hardening run; the step count is not evidence of it.

---

## 32. Amendment not propagated

**Smell.** A qualifier or exception is added to the requirement, and the running text that explains the same rule still states the unqualified version.

**Instance.** A membership-change rule gained an exception for removing a node that is already down. The explanatory paragraph still said the rule "forbids beginning a change from a set that is already below its tolerated faults", with no exception, and the decision row had the same gap. Anyone reading the running text and not the requirement would apply the rule wrongly.

**Check.** Before amending, list every place the rule appears: the requirement, the running text, the decision row, the risk row, the goal it serves, the open question that proposes it, and the out-of-scope entry. Grep the rule's distinctive noun, because the running text never cites ids.

**Fix.** Amend all of them in one pass, then re-read the section to confirm it no longer argues both ways.

---

## 33. Derivation without a domain

**Smell.** A formula is written down without the condition under which it produces a sensible value.

**Instance.** A time window was derived as W = (D − δ − ε) / 2, with no statement that this requires D > δ + ε. In a corridor whose narrowest hold is shorter than the two clock errors, the window goes to zero or negative, and nothing in the document says such a corridor cannot carry a hold.

**Check.** For every derivation, ask which variable values make it undefined, zero or absurd, and whether those values are reachable. Then state the condition.

**Fix.** Write the feasibility condition beside the formula, and say what the design does where it fails. It is usually the sentence that stops an operator discovering the failure in production.

---

## 34. Half-corrected attribution

**Smell.** A claim about an external source is corrected where a reviewer pointed, and left standing everywhere else.

**Instance.** A table row was changed to say that a classification is the design's own rather than the cited model's. A requirement and a risk row still said "the model's categories", and the table itself still sat under a heading claiming the model names those concepts. Three of four places still asserted the wrong attribution.

**Check.** Grep the claim's distinctive vocabulary: the category names, the verb, the source's name. Attribution statements are short and repeat verbatim, so they cluster.

**Fix.** Correct all of them in one edit, including headings that frame the table, and decide the ownership question once rather than per row.

---

## 35. Goal contradicting a requirement

**Smell.** A goal, non-goal or out-of-scope line describes behaviour the requirements do not have.

**Instance.** A goal promised that membership "never drops below the fault budget without a recorded decision". The requirement says an outage drops the set to three and the caps engage automatically, with no decision involved. The goal described a stricter system than the one specified.

**Check.** Read the goals against the requirements, one at a time. Every goal should be entailed by some requirement, and no requirement should contradict one. Non-goals get the same treatment in reverse.

**Fix.** Reword the goal to what the requirements deliver, or add the requirement the goal promises. A goal that nothing specifies is the easiest defect for a reader to quote back at you later.

---

## 36. Bound without its reference interval

**Smell.** A bound is stated against an interval the document never defines.

**Instance.** A requirement bounded detection to "the close of the epoch in which the break occurs", while a risk row spoke of a break discovered after a settlement window had closed. Neither the epoch's length nor its relationship to the window appeared anywhere, so the bound could not be checked.

**Check.** For every bound, name the interval in the same sentence, and confirm the document defines that interval somewhere. Two intervals in one argument need their relationship stated.

**Fix.** Define the interval, relate it to the interval the reader will compare it with, and put the relationship in the requirement rather than the running text.

---

## 37. Mechanism precondition left implicit

**Smell.** A mechanism is specified correctly, and the condition it depends on is never stated.

**Instance.** A salt derived from a collection secret and the transaction identifier is deterministic and unique, and it was written as a fix without the consequence: an endorser that is not admitted to the collection cannot read the secret and therefore cannot reproduce the salt. That constraint belongs in the endorsement policy, and it appeared nowhere.

**Check.** For each mechanism, ask what must be true for it to run: who must hold which secret, who must be able to read which state, what must be deployed before it. Then check the document states each.

**Fix.** State the precondition where the mechanism is specified and, where it changes another rule, in that rule too.

---

## 38. Unexecutable test

**Smell.** A step describes a scenario an operator cannot carry out, or one that would prove something else.

**Instance.** A test checked that "the same transaction identifier reproduces the same hash", which reads as two distinct transactions sharing an identifier, an impossible state. The intent was re-execution of one transaction, which proves determinism rather than salt uniqueness.

**Check.** Read each step as an instruction and ask who performs it and how. Anything depending on an impossible state, or on a term that has two meanings, needs rewording before it can fail honestly.

**Fix.** Say the action, not the concept: "re-execute the same transaction" rather than "the same identifier".
---

## 39. Correction not propagated to its consequences

**Smell.** A behaviour is corrected in the requirement and the explanatory text, and the sentences that described the old behaviour survive.

**Instance.** A requirement was rewritten so that, after revoking colluding participants, their orderers keep their votes and ordering continues. The risk row still said "ordering is unavailable until a new configuration forms", and the test step still asserted the same. Neither contained the rule's name, so neither was found by grepping the rule.

**Check.** Grep the **consequences** of the old claim: unavailable, blocked, stops, resumes, halts, settles, refused. The instances cluster in risk rows and verification steps, because both restate behaviour rather than cite the rule.

**Fix.** Correct them together. Then state the mechanism the new claim depends on: "ordering continues" is only true if revocation leaves consensus participation alone, and that premise must be written down or the correction is another guess.

---

## 40. Malformed table

**Smell.** A row one cell wider than the table.

**Instance.** A table of three columns gained a row with four cells, because a value was inserted into a row that had been drafted against a wider table. Every markdown renderer shows the row wrong, and no citation, figure or readiness audit reads table structure, so it survives all of them.

**Check.** `scripts/audit_tables.py`, then read the row against the headers.

**Fix.** Cut or merge the cells. Then read the sentence that introduces the table, because the same edit tends to leave a stale count in the running text.

---

## 41. Requirement defers to the narrative

**Smell.** A requirement points somewhere else for its own content: "the out-of-band path the ordering section states", "as described below", "see the section above".

**Instance.** A requirement ended by referring to a path "the ordering section states", making the requirement unreadable and untestable on its own. A reader or a test author has to find the narrative, and the narrative can change without the requirement moving.

**Check.** Read every requirement alone. Any sentence whose subject is somewhere else in the document is a defect, and any reference to a section rather than a named requirement is the tell.

**Fix.** Restate the rule in the requirement. Cross-reference a requirement id where the detail genuinely belongs elsewhere, not a heading.

---

## 42. Untestable expectation

**Smell.** A requirement states what is expected, likely or usual, rather than what must hold.

**Instance.** A membership-change requirement said a reconfiguration "is expected to commit under the current quorum". Nothing can pass or fail that sentence, and it hid the fact that the rule was an unconfirmed platform assumption.

**Check.** Look for is expected to, should normally, typically, in most cases. Each is either a bound that can be written precisely or an assumption that belongs in an assumptions list with a test.

**Fix.** Rewrite as a requirement if it is a rule, or move it to the assumptions table and cite the test that settles it.

---

## 43. Impossible-state assertion

**Smell.** A test asserts an outcome in a state where the outcome cannot occur.

**Instance.** A step stopped two of four ordering nodes, where writes are refused, and then required a deferred settlement cycle to continue. A cycle cannot commit without a quorum, so half of that step could never pass, and it contradicted its own earlier sentence.

**Check.** For each assertion in a step, ask whether the preconditions of that assertion hold in the state the step has just created. Steps that test two states in sequence are the usual place this happens.

**Fix.** Split the step by state, and assert in each state only what that state permits.

---

## 44. Count in the text disagrees with its list

**Smell.** "Three things" above four rows, "four reasons" with five bullets.

**Instance.** An assumptions table grew a sixth row and its introduction still said "Three things this design relies on". The list was right and the count was stale, which undermines a reader's trust in both.

**Check.** Count the rows, not the sentence. Do it after every table edit, in both the intro and any summary elsewhere.

**Fix.** Update the count, or drop it: a sentence that does not need a number cannot go stale.

---

## 45. One term, two scopes

**Smell.** A word means one thing in one clause and something else in another.

**Instance.** A requirement permitted removing a node that is "down or revoked". Elsewhere, the same document showed that a revoked colluder keeps its vote, so a revoked node cannot be removed the same way. The word carried two scopes: signatures withdrawn, and participation withdrawn.

**Check.** For each term that appears in more than one rule, write the definition once and compare every use against it. Revoked, removed, suspended, failed, and degraded are the ones that drift.

**Fix.** Give each scope its own words, or qualify the term at the point of use: "revoked and not colluding" rather than "revoked".

---

## 46. Threshold counts the wrong population

**Smell.** A trigger keyed to a count whose population is not the population the reader, or the test, has in mind.

**Instance.** A degraded-ordering requirement said it applies "while its remaining members still form a quorum" and that "below a quorum nothing settles". Both clauses counted *members* as one population. But the document elsewhere establishes that a revoked participant keeps its orderer's vote, so after revoking two colluders the set has **two trusted members and four voting orderers at once**. Read literally, the requirement said nothing settles while the risk row and the test said ordering continues with the caps engaged. One phrase, "a quorum", was doing the work of two different thresholds.

**Why the existing classes missed it.** Class 45 covers a *term* carrying two meanings, and its check is to define the term and compare the uses. That check looks at nouns like revoked and removed, not at the number attached to a noun. Class 6 (arithmetic) recomputes a figure, and class 35 compares a bound with its interval. None of them asks **which set the count is over**.

**Check.** For every threshold in the document, write three things side by side: the number, the noun it counts, and the state in which that noun can be counted two ways. The tell is a noun whose population changes as a side effect of another rule: members, nodes, parties, orderers, vouchers, signatures. Then confirm the same noun means the same set everywhere it carries a number.

**Fix.** Name each population separately and key each threshold to its own noun: caps on trusted members falling below four, settlement stops on live voting orderers falling below three. State in the requirement that the two move independently and why they diverge.

**Variant: a constant threshold over a configuration that varies.** The same requirement then said settlement stops below **three** live voting orderers. That is right for a four-member set and wrong for the three-member set a removal leaves, whose own quorum formula gives two. The population was named correctly and the number was still wrong, because the configuration changed under it. Any threshold on a set whose size changes must be stated relative to the configuration in force, or recomputed per size.

---

## 47. Citation to a requirement that does not carry the claim

**Smell.** A cross-reference points at a requirement that owns the *topic* but does not contain the *claim*.

**Instance.** A requirement said the fault classification, the budget and "the change rules that keep quorum" are stated in the ordering policy design, citing that design's first requirement. The first requirement classifies faults. It says nothing about reconfiguration quorum, so the citation satisfied every automatic check — the id exists — while promising a rule that was nowhere in the set.

**Check.** For each cross-document citation, read the target requirement's text and find the specific sub-claim being borrowed: not the topic, the sentence. A citation that covers three claims and only the first two are there is the common shape.

**Fix.** Either point at the requirement that does carry it, or write the rule where it belongs. A citation is not a substitute for the rule existing.

---

## 48. Unowned rule cited as if owned

**Smell.** Two documents treat a rule as belonging to a third, and the third does not have it.

**Instance.** A membership rule was cited from one design and described as an "expectation" in the running text of another, with a note that it must be confirmed. Neither document owned it, so it lived as an assumption in one and a promise in the other.

**Check.** For each rule stated in more than one document, name the document that owns it in one sentence. If you cannot, no document owns it.

**Fix.** Write the requirement into the owning document, then reduce the other places to a citation plus, where genuinely unknown, an assumption about the platform behaving as the rule states. That is a much smaller claim than "expected to".

---

## 49. Fallback not independent of what it checks

**Smell.** A control or fallback is operated by the same party whose behaviour it is meant to evidence.

**Instance.** A proof requirement's fallback was an attestation signed by the operator's own audit node. At launch the network also operates three of the four orderers, so the attestation was the operator vouching for the operator, adding no independence at all. Nothing in the text said so, and a reader could reasonably take "fallback" as "weaker but independent".

**Check.** For each control, fallback or evidence path, list who operates it and who could break the thing it checks. If they are the same party, independence is absent and the text must say when it arrives.

**Fix.** State the condition under which the fallback gains independence, such as ordering spread across independent operators or a participant verifying it, and state plainly that it does not add independence before then.

---

## 50. Conformance vocabulary diverges from the source

**Smell.** A document claims conformance to a standard or paper and then renames its concepts.

**Instance.** A conformance table matched the cited paper's layers and cited it correctly, but listed "Key management" and "Privacy" where the paper discusses keys and credentials, and confidentiality. The claims were defensible; the names were not the source's, so a reader checking conformance cannot map row to page.

**Check.** In any conformance or mapping table, put the source's own term in the row beside yours: "Key management, the paper's keys and credentials".

**Fix.** Use the source's words, or carry the alias. A mapping that renames both sides is a summary, not a conformance claim.

---

## 51. Comparison operator mismatch

**Smell.** Two rules constrain the same quantity with different operators, and neither says which population or state it applies to.

**Instance.** One requirement said a representation "must never exceed" the locked value; the invariant paragraph said the two "must be equal" at the epoch cut. Both were reasonable, and together they were unsatisfiable while value was in flight, because a lock waiting for finality is above the minted supply and a burn awaiting release is below it.

**Check.** For each quantity that more than one rule mentions, list the operator each rule uses and the state it applies in. Equality at a cut and an inequality at all times are compatible only if the cut excludes the in-flight cases by name.

**Fix.** State the comparison once, with its population and its exclusions, and make the other rule point at it.

---

## 52. Limit computed from the limited party's own report

**Smell.** A ceiling, quota or threshold is derived from a number the party it constrains supplies.

**Instance.** A mint ceiling was "derived from the recorded locked value", and the adapter that observed the lock was the only source of that value. A compromised adapter could inflate the lock and raise its own ceiling, so the control existed only on paper. The reconciliation that would have caught it read the same figure from the same adapter.

**Check.** For each limit, name who produces its input and who is constrained by it. If they are the same party, the limit is self-attested. Then check whether any check reads the position through an independent path.

**Fix.** Take the limit from a source the constrained party cannot write, and read the position it is checked against through a path that is not that party. Where no independent path exists, say the trust is accepted, record who accepted it, and name what bounds the exposure instead.

---

## 53. Check with no unavailable path

**Smell.** A control is specified, and nothing says what happens when the control cannot run.

**Instance.** A reconciliation read an independent foreign position. The text covered the case where a ledger admitted no second path, but not the read being unavailable at the cut or disagreeing with the adapter. Disagreement should halt and unavailability should not, and neither was stated, so an outage of the check looked the same as a failure of the thing checked.

**Check.** For every check, ask what it does in four states: passes, disagrees, cannot run, and does not apply. Most designs specify only the first two.

**Fix.** Give each state a name and a release. A check that cannot run usually means hold new work and keep the old, not halt, because nothing has been shown to be wrong.

---

## 54. Waiting state with no exit bound

**Smell.** A hold or pause is introduced with no maximum, so it can last as long as the condition does.

**Instance.** A read hold stopped new credits while an independent read was unavailable and lifted on a later successful read. If the read never came back, the asset ran indefinitely on the very report the read existed to check.

**Check.** For each waiting state, ask what happens if the thing it waits for never arrives. If the answer is "it waits", the state needs a bound and a named next state.

**Fix.** Bound it in the unit the document already uses, and name what it becomes at the bound, such as an operator suspension that needs a recorded decision.

---

## 55. Stop state with no named release

**Smell.** Something halts, and the design does not say what un-halts it, or says a release that no mechanism can produce.

**Instance.** An issuer's refusal to fund an unreachable lock was described as "a break allocated under TKN-R14" with no release condition, no definition of refusal, and no deadline, so the halt had no route out. The general release rule, "reconciliation agrees", cannot conjure value that no longer exists.

**Check.** For every stop state, name the actor and the evidence of its release. If the release is an external act, say what the actor must do, within what time, and who records it.

**Fix.** State the release, and if it is the exception to a general rule, say so where the general rule is stated as well as where the exception lives.

---

## 56. Several terms for one unit

**Smell.** The mirror of one term with two scopes: one unit wearing several names.

**Instance.** A document measured the same reconciliation period as an "epoch", a "settlement epoch" and a "settlement cycle", while a "settlement window" was a different figure defined by another design. Rules inherited the confusion: a rollback deadline of "two epochs" and a fee age of "one settlement cycle" were the same duration described two ways.

**Check.** Collect every time, size or money unit and count the names. Then check whether any rule inherits a unit it does not name.

**Fix.** One name per unit, defined once, with the relation to any similar unit stated. Where a rule inherits a period, say which period.

---

## 57. Orphan rule

**Smell.** A rule exists in the running text, a decision table or a rollout step, and no numbered requirement owns it.

**Instance.** An exit path was published in a rollout step, tested by a verification step, and described in an open question, but no requirement mandated it, its per-class price, or the refusal of admission without it. Deleting the rollout row would have deleted the rule.

**Check.** For every "must" sentence outside the requirements section, name the requirement that owns it. If there is none, the rule is homeless.

**Fix.** Write the requirement, and reduce the running text to a citation. A test that cites two requirements neither of which states the rule is the tell.

---

## 58. Placeholder value in a rule

**Smell.** A rule defers its own number to something that does not state it.

**Instance.** "A stated fraction of the corridor's settlement window", "the longest outage the asset's terms allow", "a stated bound". Each reads as specified and none could be tested, because no document fixed the figure.

**Check.** Grep for stated, agreed, as required, appropriate, and the terms they lean on. For each, ask which document states the figure and where.

**Fix.** Fix the number, or name the record that holds it and the gate that sets it. A rule that cannot be measured cannot be verified.

---

## 59. Test covers one member of an enumerated set

**Smell.** A rule lists nine things and the test exercises one.

**Instance.** A capability declaration named nine mandatory fields. The test omitted the finality model and confirmed refusal, which proved the mechanism for one field out of nine and would pass while the other eight were unenforced.

**Check.** Count the enumeration in the rule, then count the cases in the step. A difference is untested coverage, not a shortcut.

**Fix.** Run the test once per member, or state why the mechanism makes the others follow and test that reason.

---

## 60. Requirement gated by a later open question

**Smell.** A requirement's content depends on a question whose decision gate falls after the approval it is being approved with.

**Instance.** Two requirements depended on open questions decided at reviews that came later, so approving the design approved rules with no settled content. One of the questions was even resolved by a requirement added later, leaving the dependency pointing at nothing.

**Check.** For each open question, name the requirements that depend on it and each gate date. Any gate after the current approval makes those requirements conditional.

**Fix.** Either adopt the proposal as written unless overturned at its gate, and say so, or make approval conditional on the gate. A requirement depending on a proposal is not yet a rule.

---

## 61. Claimed measurement with no performing step

**Smell.** A sentence in the running text, or a readiness cell, says a property is measured, tested or recorded; no step performs it.

**Instance.** A token design's running text said the halt-key conflict "is accepted rather than avoided, and it is measured with the obligation key", and its capacity readiness cell claimed contention on "the obligation key and on the halt key measured". The verification step measured only the obligation key, so the halt key's conflict rate under halt, lift and lapse traffic was measured by nothing while two summaries claimed it was done. An external reviewer quoted the running text back and asked for the measurement.

**Why the existing classes missed it.** Class 1 covers a *requirement* with no step. This class is the mirror: a *summary* claims evidence that exists. No audit reads summaries, because summaries cite no ids.

**Check.** For every claim in the running text, risk rows and readiness cells that something is measured, tested, recorded or rehearsed, find the step that performs it. A summary is exactly the text no mechanical audit reads.

**Fix.** Add the step that performs the claimed measurement, or correct the summary. When a summary and a step disagree, the summary usually states the intent and the step is what drifted, so the step is the thing to fix.

---

## 62. Check bound to the wrong reference

**Smell.** A precondition reads state its layer cannot see, gates the wrong event, or checks the wrong party.

**Instances.**
- An obligation record checked that the payer "holds enough" on the payer's balance. That balance was the contract's own record of obligations, not the custodian-side balance the sufficiency was about, which the contract cannot read at all. The observable bound was the total obligations plus the new amount against the attestation the reservation pin names.
- The same record checked the beneficiary's limit at record time. The beneficiary's balance only rises at settle, so the limit was tested on an event that moves no value for that party. A reviewer caught this one.
- A settle row required "neither party is frozen". A freeze blocks outgoing value only, so a frozen beneficiary can receive. The check was written symmetric when the rule is directional.

**Check.** For each precondition, write three things: the state it reads, the event it gates, the party it constrains. Confirm the layer that evaluates the check can read that state, that the gated event is the event that moves the value, and that the constrained party is the one the rule is about.

**Fix.** Bind the check to the observable state, the moving event and the constrained party. Where the sufficiency a rule wants is genuinely invisible to the checker, say so and name the bound that is observable instead.

---

## 63. Arithmetic-shifted citation

**Smell.** After a renumbering, a reference was moved by an offset rather than re-derived. It now points at a live step that says something else.

**Instance.** A 67-to-74 step renumbering was applied as an offset to a migration readiness cell. The result cited a live step about a different clause, and every audit passed because the number existed. A later content re-derivation found it. In the same document, two verification steps cited "step 14" for the loss fixture, which had become step 16. The number resolved and the content was wrong.

**Why the existing classes missed it.** Class 8 covers references that dangle. This class covers references that survive by pointing at the wrong live target, which is worse, because every audit passes.

**Check.** After any renumbering, read each cited step and confirm it is the step the citation needs. A renumbering changes a list's order, not its meaning; only the content decides what a lens, row or step should cite.

**Fix.** Rebuild the numbering deterministically from the step list, then re-derive every citation from the content of the cited step. Never shift a number arithmetically, even when the shift looks uniform.

---

## 64. Refusal with no continuation

**Smell.** An operation refuses, and nothing says what happens to the work it was moving.

**Instance.** A settlement operation refused when the payer was frozen. The refusal left the obligation open with no rule naming who moves it next. It could neither settle nor close, so a refused instruction waited on nothing, forever. The fix gave the refusal its exit: the obligation stays open for the next cycle, and a separate return operation closes it when the accepting service gives up.

**Why the existing classes missed it.** Class 54 bounds waiting states and class 55 names stop-state releases. A refusal is neither: it is a state transition for the work that no rule was written for, because the refusal reads as a non-event.

**Check.** For every "refused" in an operations table, ask what state the work is left in and who can move it next. If no rule names the next state, the refusal is a trapdoor.

**Fix.** Name the continuation: a retry, a stay-open with its cycle, or a release operation with its caller and precondition. The waiting state a refusal creates needs the same exit bound as any other waiting state.

---

## 65. Refusal with mandated side effects

**Smell.** A rule requires an operation to refuse and record something in the same transaction. On most ledgers a refused transaction writes nothing.

**Instance.** A risk row and a verification step said a failing custodian receipt is "refused and recorded as a break". The ledger records nothing on a refusal, so the requirement was unsatisfiable as written. Worse, the refusal hid the failure it existed to catch: with the receipt refused, the attestation pointer kept the older, higher balance and the identity still appeared to agree while the custodian was short.

**Check.** For every mandated refusal, ask what the platform does to state when a transaction refuses. If the rule needs evidence of the refused thing, the evidence needs a transaction that succeeds.

**Fix.** Make the operation succeed and record the break in the same transaction (accept the receipt, write it, open the break and the halt), or give the recording its own operation. Never put the evidence and the refusal in one transaction on a platform where a refusal writes nothing.

---

## 66. Exception path breaks the arithmetic

**Smell.** A derivation closes on the main path and goes wrong on a recovery or exception path that was added after the figure.

**Instance.** A loss rule computed write-down shares over the population of all holder balances. A later halt rule let an unsettled obligation settle after a re-pin on a lapse. That path put the payer's provisional claim inside the write-down population, so a write-down consuming it drove the payer's balance negative and the shares past their caps. The exclusion, open obligations out of the share population and back intact through the return, was forced by the path, not chosen for tidiness.

**Why the existing classes missed it.** Class 5 recomputes a figure against its constraining figure. This class recomputes it against its *paths*: the exception paths are the ones nobody re-derives, because they are the ones the figure was written without.

**Check.** For every figure, list every path that writes the quantity it is computed over, including recovery, lapse, re-pin and refusal-exit paths. Recompute the derivation under each path's preconditions.

**Fix.** State the population and the exclusion in the rule that computes the figure, and test the exception path's arithmetic explicitly. The step that settles after a re-pin should confirm the excluded amount returned intact.

---

## 67. Writer change without recomputing the identity

**Smell.** An operation's effect changes, and the conservation identity over the state model is not recomputed.

**Instance.** A review round changed an obligation record from crediting the payer's provisional claim to debiting the payer, to satisfy a limit-check finding. The change broke the supply identity twice over: the record debited a balance the total had not yet counted, and settle debited the payer again while reducing the total. A double debit, and an identity that failed at the very boundary the rule existed to check. The fix satisfied the reviewer's finding and shipped in a revision. Only a self-review pass that recomputed the identity over every writer caught it.

**Why the existing classes missed it.** Class 28 catches a fix that violates a stated invariant. Here the violated thing was arithmetic, not a listed invariant, and no rule said "do not double-debit". Only recomputation catches it.

**Check.** For any value model, write the conservation identity as a named rule: what enters, what moves, what leaves, what the total equals at a boundary. After any change to an operation's effect column, recompute the identity at every boundary, after each operation and in each refusal state. The newest text in the document is your own last fix, and it has had the least review.

**Fix.** Choose the book that closes at every boundary. Record it as a decision row with the rejected alternative, and give the identity a verification step that can fail at each boundary.

---

## 68. Cause enumeration instead of state

**Smell.** A rule enumerates the causes of a condition instead of naming the condition, so every new cause must be patched into the enumeration.

**Instance.** A reservation-expiry rule said reservations survive the cut-off "during a halt of R14, R20 or R21". A receipt-driven halt under a later rule, and an operator-raised halt, were none of those, so reservations expired under halts the rule meant to cover. The same defect sat in a lift row citing "R14, R20 or R21" while a receipt-caused incident had no named lift authority, and two other places in the same document already said "any halt".

**Why the existing classes missed it.** Class 23 diffs two lists and class 45 splits a term's scopes. Neither asks whether a list should exist at all: the state the causes produce is the checkable thing.

**Check.** For each rule that triggers on a condition, ask whether it names the condition or a list of its causes. If a list, ask what happens when a cause is added, and grep for the causes the list omits.

**Fix.** State the state predicate, "while any halt is in force, whatever caused it", and let the causes live where they are defined. An enumeration inside a rule is a second source of truth about a state the state model already owns.

---

## 69. Writer column incomplete

**Smell.** A new operation writes a state key, and the key's writer list does not name it.

**Instances.** A non-emergency halt took effect at the second approval, which started the accrual. The approve operation was listed in the incident key's writers and not the halt key's, so the accrual start had no writer. In the same document, the loss event and the attestation receipt both wrote the halt and incident keys in their own transactions, and neither was in the writer columns. The layer key omitted the loss event as a writer of the draw.

**Why the existing classes missed it.** The citation audit proves every requirement id cited exists. Nothing audits the state model's writer lists against the operations that actually write the keys.

**Check.** For every state key, derive the writer list mechanically from the effect columns of the operations table, and diff it against the writers the state model lists. Any operation whose effect mentions a key is a writer of that key, including operations added in earlier rounds.

**Fix.** Keep one writer column per key, and update it in the same edit that adds or changes any operation's effects. The writer list is also the enumeration a conservation identity is recomputed over, so a missing writer is a missing term in the arithmetic.

---

## 70. Precedence between overlapping duties unstated

**Smell.** Two rules can both govern one operation in one state, and the document says neither which wins nor what the suspended duty does meanwhile.

**Instance.** A freeze refused an obligation return while another rule required the service to keep returning refused obligations. Both were individually correct, but the document did not say the freeze wins, that the service keeps retrying, or that the settle is refused for the same freeze, so no other path could close the obligation while the freeze stood.

**Why the existing classes missed it.** Class 27 covers a hard conflict, one rule forbidding what another mandates. Here the rules coexist: the duty tolerates its own deferral, so no conflict fires, and the document reads as consistent while the runtime answer is undefined.

**Check.** For each operation, list every state that can gate it (halts, freezes, cut-offs, lapses, retirement). Wherever two can hold at once, name the winner per pair and the loser's continuation: who retries, what closes the obligation instead, and what happens when the winner lifts.

**Fix.** State the precedence in both rules, with the suspended duty's continuation. The winning rule says why it wins; the losing rule says what it does while it waits.

---

## 71. Suspension cause conflated

**Smell.** Every suspending cause is treated as the same suspension, when they differ in what they hold and which clock owns it.

**Instance.** Under an asset freeze alone, a cut-off released a reservation's headroom while the payer's claim stayed counted in the obligation book. Under a halt, the reservation kept its headroom until the return could run. The document said "the return waits" for both causes, leaving the headroom's owner ambiguous under each.

**Check.** For each reserved quantity, ask who holds it during each suspending cause, and after each cause's own expiry, separately per cause. If two causes share one row or one sentence, ask whether they really share a clock; the answer is usually no.

**Fix.** One row per suspending cause, naming what is held, what releases, and which clock (the reservation's expiry, the cause's window, the lift) owns each release.

---

## 72. Near-vacuous invariant

**Smell.** An identity is stated as if it needed a runtime check, when one half is true by construction and only named comparisons can fail.

**Instance.** "The balances sum to the total" was carried as a checkable rule. No runtime comparison can see that half fail, because every operation that writes one total writes the other. The live checks were the total against the custodian's attested balance, and against the open obligation records a recount recomputes.

**Why the existing classes missed it.** Class 2 covers a mandated action that is already true. This is subtler: the rule is an invariant, the invariant is true, and the defect is that its test passes vacuously, so the two comparisons that can actually fail go unnamed and untested.

**Check.** For each stated invariant, ask which comparisons can actually disagree at runtime. Name those as the live checks. Label the rest true by construction. If you cannot name one live check, the invariant's test will pass forever without proving anything.

**Fix.** Restate the invariant with its live checks, and move the by-construction half into the explanation. The test exercises the live checks, not the tautology.

---

## 73. Prior fix not tested against the enumerated states

**Smell.** The previous round's fix is the newest, least-reviewed text in the document, and a fix applied against a table or a state enumeration covers some states and misfires on others.

**Instance.** A round added "a halt in force cannot lapse" to a lapse rule. The surrounding rules enumerated three halt states: unconfirmed, confirmed, and caused by a recorded break. A confirmed halt must not lapse at all, only its lift clears it, so the fix made the wrong states safe and the reviewer's next round was spent undoing it.

**Why the existing classes missed it.** The re-read-your-fix advice exists, but as a wording check. The defect is a missing enumeration read: the amended sentence was never asked to give a verdict for every state the thing it amends can be in.

**Check.** After every fix, re-read the amended sentence against every state the surrounding rule, table or row enumerates. Each state must get the correct verdict from the amended text alone. Write the states out; do not trust the fix's phrasing to imply them.

**Fix.** Correct the misfiring states first, then re-run the enumeration read, then check whether the misfiring state needs its own risk row and verification step.

---

## 74. Quantity computed at two aggregations

**Smell.** The same arithmetic is written once per member and once over the whole, and the text drifts between them.

**Instance.** A loss event's population was stated as each holder's obligation balance less that holder's open obligations, per holder. The neighbouring rules counted the obligation book in total, and the loss row subtracted as if the total were the operand. A reader could not tell at which population the loss was computed.

**Why the existing classes missed it.** Class 46 covers thresholds counting the wrong population. This is arithmetic: two operands of one identity carrying different populations, so the identity is true at one aggregation and false at the other.

**Check.** For every operand in a stated identity, write its population beside it: per holder, per asset, per book. An identity must hold at one stated population, and any per-member exception must be re-derivable from the aggregate rule.

**Fix.** State the population at every operand and rewrite the identity at one population. Where the population differs between the rule and its test, the test is testing a different rule.

---

## 75. Compared quantity typed as a flag

**Smell.** A rule compares an amount against a quantity the document never types, so the comparison is unexecutable as written.

**Instance.** An attestation carried an "earmark" that rules compared amounts against. Nowhere did the document say it is a number in minor units that the custodian asserts, so the comparison rules read as if a state were a quantity.

**Check.** For every comparison ("takes X past Y", "exceeds Y", "is below Y"), find where Y is defined and confirm the definition carries a type and units: a number in minor units, a count, a duration. A name with no type is not an operand.

**Fix.** Type the quantity at its definition site. Keep the short name as shorthand in running text, but let the definition carry the type, and re-read the comparison sites against the typed definition.

---

## 76. Step citation covers the topic, not the assertion

**Smell.** A verification step carries several assertions, each owned by a different rule, but cites the rules of the topic generally.

**Instance.** A record battery exercised a halt refusal, a freeze refusal, an attestation age refusal and an earmark overrun, citing only the halt and freeze rules. The age and earmark refusals exercised a different pair entirely, so half the step's assertions had no cited owner.

**Why the existing classes missed it.** Class 47 covers a citation that does not carry the claim, found by reading the target. This is the inverse: the target is right, but the step bundles several assertions and the citation covers only some of them. The citation audit passes, because the ids resolve and the topic overlaps.

**Check.** For each assertion clause in a step, name the rule whose failure makes that clause pass or fail. A citation that covers only some assertions of a multi-assertion step is a mis-cite even when the id resolves and the topic matches.

**Fix.** Cite per assertion, or split the step so each sentence carries its own citations. One refusal, one cite.

---

## 77. Exception visible only in the refusing rule

**Smell.** A permissive rule appears to allow an operation that another rule refuses in a state the permissive rule does not mention. A reader of the permissive rule alone gets the wrong answer.

**Instance.** A freeze rule refused every value-moving operation "other than a return of value already held", which reads as permitting an obligation return. The obligation return is not a return of value already held, it reverses a provisional claim, so the freeze refused it under a different rule. Nothing in the permitting sentence said so; the reconciliation lived only in the refusing rule.

**Why the existing classes missed it.** Class 12 covers tables contradicting requirements. Here nothing contradicts: each rule is correct, and the defect is distribution. The permitting rule is incomplete on its own, which no cross-read catches because there is nothing to disagree with.

**Check.** Read each permissive rule alone. For every operation it appears to permit, search the set for a rule that refuses that operation in any state. If one exists, the permitting rule must carry the carve-out with its cite.

**Fix.** State the exception in the permitting rule, citing the refusing rule, and say why the operation is different. The refusing rule keeps the mechanism; the permitting rule loses its false implication.

---

## 78. Carve-out lives only in a table row

**Smell.** A state table's row narrows or widens a rule, and no requirement carries the narrowing.

**Instance.** A halt recorded by a transaction (from a receipt or a loss record) could not lapse, but the governing rule stated only the incident window and its confirmation. The exception existed solely as the Lapse row's refusal cell, so the rule a reader cites and the row a reader executes disagreed about scope.

**Why the existing classes missed it.** Class 57 covers rules that live only in running text. A state table is easy to trust as if it were normative, and a refusal cell reads with the authority of the table. But a row is a restatement; the requirement is the rule.

**Check.** Grep each state table for normative verdicts (cannot, must, only, is refused) and ask which rule each verdict narrows or widens. A verdict whose narrowing has no home in a requirement is an orphan in disguise.

**Fix.** Move the carve-out into the governing requirement, and reduce the row to a restatement of it. If the carve-out deserves a risk row and a step, add them with the requirement.

---

## 79. Compound verification step

**Smell.** One step asserts several independent outcomes, so a failure cannot be attributed, a citation cannot be precise, and a later fix cannot renumber around it cleanly.

**Instance.** A step asserted a refusal, the ledgers unmoved, then the unfreeze, the retry succeeding, the obligation closing, and the headroom visible to another sender: seven assertions. The reviewer asked for the split before the citation could even be corrected, because a cite for a step that bundles a refusal and its continuation covers only half of what the step does.

**Why the existing classes missed it.** Class 3 covers compound requirements. Steps are its mirror, but they were found by reviewers three rounds running, one step per round, because no check counted the assertions inside a step.

**Check.** Count the assertion clauses per step: each "confirm" and each semicolon-separated assertion is a check. Four or more is a split candidate, and a step that carries a refusal and its continuation is a split candidate regardless of count. Run `scripts/audit_step_assertions.py`; it lists the heaviest steps so you can read and decide.

**Fix.** Split by scenario, or by refusal-then-continuation. Renumber, re-derive every later reference, and give each half its own citations.

---

## 80. Lens row with no owner action

**Smell.** A readiness row names a concern without naming the rule or the drill that rehearses it, so the owner has nothing to do.

**Instance.** A topology lens row cited "anchor ledger failover" as its evidence. The design set names the loss-tolerance requirement the anchor ledger owns, and a drills document names the ledger quorum loss and ledger restore scenarios that exercise it. The row named neither, so the ledger lead reading their lens had a topic and no action.

**Check.** Each readiness row must name a requirement the owner can act on, and where the concern is failure containment, the step or drill that rehearses it. A topic noun with no id is a pointer, not a row.

**Fix.** Name the requirement and the drill or scenario in the row. If no drill exists for a containment concern, that is a coverage gap in the drills document, not a wording fix in this one.

---

## 81. Evidence inflation in a lens

**Smell.** A readiness lens cites every step that touches its topic, drowning the steps that actually prove the lens's concern.

**Instance.** A failure lens cited 34 steps, of which 28 inject a failure or measure a bound the lens owns. The other six were acceptance, ingress and idempotency steps owned by other lenses. The reviewer asked for the containment steps only, because a lens that lists everything proves where to look for nothing.

**Why the existing classes missed it.** The readiness audit proves every cited step exists and the union covers every step. Nothing asks whether a step belongs in the lens that cites it, so lenses accrete steps by topic adjacency, one round at a time.

**Check.** For each step in a lens, ask: does this step inject the failure this lens is about, or measure the bound this lens owns? If neither, move it to the lens that owns it. Then check the union: every step must still be cited by some lens, or be confirmed redundant.

**Fix.** Trim to the steps that exercise the concern, re-home the rest to their owning lenses, and verify the union of all lenses still covers every step.

---

## 82. Wire left open across rounds

**Smell.** A cross-document citation is deflected round after round as the other document's business, while it blocks approval of this one.

**Instance.** Four cross-document references from a token semantics design to an access design were deflected twice with "confirm against your copy of the access design". The reviewer approved everything else twice. The closure took one read of the target requirements, confirming each carried the claimed sentence, and could have been done in round one.

**Why the existing classes missed it.** Class 48 covers a rule nobody owns. Here the rule has an owner and the text is right; the defect is procedural: the deferring document's author treated confirmation as someone else's action, and the open wire became the only remaining item two rounds later.

**Check.** Before submitting for review, run `scripts/audit_wires.py`, read every cross-document citation at its target, and quote the target sentence in the round report. A deflected finding still gets the wire read and confirmed by the author who cites it. If the target does not carry the claim, that is class 48, and it is yours to raise.

**Fix.** Close every wire before the review, not after it. The report quotes the target text per wire, so the reviewer spends their round on the design, not on your references.

---

## 83. Stacked clauses

**Smell.** One sentence piles a second relative clause onto one noun, or a third subordinator opens before the first closes. It reads as smooth to its author, because every clause was added while editing, and fails for the reader at exactly the point where the stacking lands.

**Instance.** A verification step read: "record one obligation, settle a second and have a third returned, and confirm after each operation that the totals and the per-holder balances agree with the effect columns of the operations table" — 57 words, five connectives, one noun carrying the whole chain. In the same run, a review fix itself introduced a 40-word stacked sentence when two refusal groups were merged into one; the stacking audit caught the fix, not the review.

**Check.** Run `scripts/audit_stacking.py`. Length is not the trigger; connective density is. A 40-word sentence with one claim and one citation reads fine, while a 30-word sentence with two relative clauses does not.

**Fix.** Split at the second relative clause or the second subordinator, not at the commas, and keep every citation attached to the claim it supports. Then re-read the split version: a consequence can start reading as its own rule once it has its own sentence.

---

## 84. Threshold fixed while the configuration varies

**Smell.** A threshold is written against one configuration, while another rule changes the configuration it counts.

**Instance.** An ordering rule forbade membership changes "below three orderers", on a set whose own removal rule could take it to three members, at which its quorum is two. The threshold was correct for the launch configuration and wrong for the one its neighbouring rule could produce.

**Why the existing classes missed it.** Class 46 covers a threshold counting the wrong population. Here the population is right and the number is right; the defect is time. The threshold is stated once, the configuration varies under it, and nothing recomputes.

**Check.** For every threshold, name the configuration it is stated against, then search the set for rules that change that configuration. If any exists, state the threshold against the configuration in force, or recompute it per size, and name the floor at which the rule it protects stops holding.

**Fix.** Tie the threshold to the configuration in force, or make it a function of size. A threshold that survives a configuration change by accident is a rule that holds only at launch.

---

## 85. Scope claim with no wire

**Smell.** A document attributes a claim to the production scope that the scope does not state, or restates a scope figure, class, owner or deadline with no citation at all. No wire exists to fail, so every mechanical gate stays green.

**Instance.** Three in one alignment pass. A foreign-connectivity design called its capability declaration "the interoperability declaration the payment scope requires (SCP-R18)" — the scope contains no such requirement, and the cited rule is the response-semantics one. A token design's authority table said the programme's governing body is "named in the production scope"; the scope names no governing body. An anchor rule and the scope's removal rule cited each other for a five-business-day deadline neither stated; the number lived in the scope's running text, so no rule owned it.

**Why the existing classes missed it.** Class 48 names a rule nobody owns when a citation points at a target that lacks it, and the wire audit resolves only the links that exist. A false attribution rides a valid link, and a restated figure with no link never enters the audit at all. The gate is link-level; the defect is claim-level.

**Check.** Extract the wire map, read every document↔scope wire in both directions at its target, then inventory the document's uncited scope-shaped claims — classes, numbers, caps, owners, deadlines, pauses — and home each in the scope or drop the attribution. A number homed in running text alone is the homeless-number variant: write it into the owning rule.

**Fix.** Give the claim one normative home: the scope states it as a rule and the document cites that rule, or the document owns it and drops the scope attribution. Never leave a scope-shaped claim attributed to the running text.

---

## 86. Duplicate rule that outlaws its own retry

**Smell.** The duplicate rule returns the original outcome for a repeated key, and the same document tells the participant to retry a retryable failure under that key. The retry can never succeed: it is answered with the original refusal every time.

**Instance.** A contract required "a duplicate returns the original outcome", published a table marking some rejections retryable, and told the participant to retry with the same key. A retryable rejection could never clear. The verification step tested the marking and the replay separately, so both assertions passed while the pair was impossible.

**Why the existing classes missed it.** Class 27 covers two rules that block each other in one state. Here each rule is correct alone; the defect is an exception the duplicate rule needs and does not carry, because the retry path is described in the running text three sections away.

**Check.** For every idempotency rule, name which outcomes are terminal. A documented retry path must name the outcome it is allowed to retry and say that the key is left unconsumed.

**Fix.** Carve the retryable case out of the duplicate rule: a rejection marked retryable leaves the key unconsumed so the corrected retry is processed. Record the choice as a decision with the alternative (every rejection consumes the key), and test the retry, not only the replay.

---

## 87. Key element the retrying party rewrites

**Smell.** A duplicate-detection key includes a field that a retransmission regenerates, so the retry arrives with a different key and is treated as a new payment.

**Instance.** An ISO 8583 key was the composite of the trace number, the retrieval reference, the transmission date and time and the acquirer identifier. A sender regenerates the transmission timestamp on each transmission, so every retry looked new. The risk table carried the consequence as residual instead of the key design as the cause.

**Why the existing classes missed it.** Class 46 covers a threshold counting the wrong population, and class 23 a field list missing an entry. This key has the right fields from a uniqueness view and the wrong ones from a retransmission view, and nothing in the document states which party rewrites what.

**Check.** For each key element, ask who writes it and whether a retry writes it again. Ask the same of any element the sender assembles per transmission.

**Fix.** Key only on elements a retry must repeat, and say so in the rule: "each of which a retry must repeat unchanged". Where the unstable element is genuinely needed for uniqueness, replace it with one the retry preserves, and move the residual from the risk table to the rule.

---

## 88. Key not scoped to the operation

**Smell.** One identifier keys every message about a payment, so a return, a reversal or a cancellation is read as a duplicate of the instruction it refers to.

**Instance.** A UETR plus the message definition keyed the instruction, but the return, the cancellation and the status request for the same payment all carry that UETR. A reversal repeating the original's trace number collided with the original's own key. Both were answered as duplicates.

**Why the existing classes missed it.** Class 46 (one term, two scopes) is about naming. This is the mirror: one key serving several operations, where the duplicate rule cannot tell "the same operation again" from "a different operation about the same payment".

**Check.** List every message that carries the key. If more than one operation carries it, the operation must be part of the key. Where one message type selects several services by a processing code, the processing code is part of the key too.

**Fix.** Add the message definition on the ISO 20022 side and the message type with the processing code on the ISO 8583 side, and test the pair: the return is processed, the replay is a duplicate.

---

## 89. Read keyed like a write

**Smell.** A status or polling request is keyed on the subject's identifier, so the second poll is answered from the idempotency record and a participant polling an in-flight payment is told "unknown" forever.

**Instance.** A status request carried the original's key, so every repeat poll returned the first answer, which had been "unknown". The status service was added to satisfy a rule that told the participant to "query with the business key".

**Why the existing classes missed it.** Class 63 covers a rule that lives in running text. Here the rule exists and the message it names exists; the defect is that the message was modelled as an instruction and inherited the idempotency semantics of one.

**Check.** For every read path, ask whether it is keyed like a write. A read must be keyed on its own request reference, name the subject's key in a separate element, be re-evaluated on every request, and neither record nor consume the subject's key.

**Fix.** Separate the two keys, state that the read is never answered from the idempotency record, and say what the answer means while the subject is still processing.

**And exempt it from the write-side checks.** Once the read carries no key, every rule that begins "look the key up first" stops applying to it: a staleness rule then refuses the resent query as stale, which is the one case the query exists for. A read that writes nothing needs an explicit exemption from each check that assumes a write, named in the check that would otherwise catch it.

---

## 90. Key cycle shorter than its retention

**Smell.** A key element repeats on a cycle, and the retention outlasts the cycle, so a new payment can collide with a live record.

**Instance.** The ISO 8583 date component carried a month and a day, so it repeated every year while the key evidence was retained "at least thirty days" and could have been retained longer. A ceiling of exactly one year still allowed the anniversary collision.

**Why the existing classes missed it.** Class 46 covers a threshold on a varying population; this is a value that wraps. Nothing in the document asks how long the key stays unique.

**Check.** For each key element, state its cycle: a date without a year, a counter, a trace number reused daily. Compare the cycle with the evidence retention, ceiling included.

**Fix.** Keep the retention strictly below the cycle and say so in the parameter that carries it. Where the retention must be longer, widen the key rather than the window.

---

## 91. Compensation before its original

**Smell.** The document governs a reversal or a return of a payment but says nothing about one arriving before the payment it refers to, and the obvious rule — reject an unknown original — lets the late original settle while the sender believes it was reversed.

**Instance.** A reversal was rejected as naming an unknown original and stated never to be applied later. A 0400 usually exists because the original timed out, so the original then arriving and settling left the two sides disagreeing about value. A cancellation request was also treated the same way, though a cancellation can be declined and therefore proves nothing about the payment.

**Why the existing classes missed it.** Class 55 covers a check with no unavailable path, and class 72 a refusal with no continuation. Both assume the refusal ends the matter. Here the refusal opens a race with a message that may still arrive.

**Check.** For every compensating message, ask what happens if the original arrives afterwards, and whether the sender has already moved value. Separate an **assertion** (a reversal, an advice, a return) from a **request** (a cancellation): only an assertion justifies blocking the original.

**Fix.** Record the assertion under the key the original would carry — built from the original message type and its data elements, not the compensating message's own — and refuse the original while the record stands. A declinable request records nothing and leaves the original to settle.

---

## 92. Blocker another party can write

**Smell.** A rule lets a participant create a record that refuses another participant's payment, and nothing requires the referenced key to belong to the recorder.

**Instance.** An unmatched reversal was recorded under the key it named, and the matching original was then refused. Trace numbers, dates and acquirer identifiers are guessable, so a participant could name a competitor's acquirer identifier and block its payment. An attacker could do the same to a known UETR with a cancellation.

**Why the existing classes missed it.** The sender is authenticated, and class 48-style ownership is satisfied. The defect is that authentication says who sent the message, not whether the key it names is theirs to name.

**Check.** For every record a message can create against a key, ask whether the sender owns that key. Name the role per message direction: the acquirer sends a reversal; the creditor agent sends a return.

**Fix.** Require the referenced key to name the sender as the party entitled to send that message, refuse anything else and record nothing — and state the residual the rule still accepts, such as a creditor agent blocking a payment addressed to it.

**The party-less key variant.** Where the key contains no party at all — a UETR with a message definition, say — the entitlement cannot be checked when the record is made, because the original is absent and the sender's claim is self-asserted. The record must then be re-examined when the subject arrives: apply it only if the arriving instruction names the record's sender as the party entitled to send that message, and discard it otherwise so the instruction settles. A record that is never re-examined is a block any creditor can place on any payment whose UETR it can guess.

---

## 93. Required distinction with no carrier

**Smell.** Several rules require codes that are distinct from one another, and no rule says where those codes live.

**Instance.** Five rules each required "its own code", a code table was required to be published, and the only carrier on the fixed-format rail was a two-character field the card scheme assigns. The document never said which field holds the network's own codes, and a later attempt to reserve "values the scheme leaves unassigned" accidentally forbade the scheme's own approval code.

**Why the existing classes missed it.** Class 48 asks whether a rule has an owner; here the rule has an owner and a published table. The question nobody asked is physical: which field, and which values in it.

**Check.** For every distinction the document requires, name the field that carries it on each rail. Then ask which values the standard or scheme already assigns, and what happens when the free range runs out.

**Fix.** Name the carrier per rail and version, let the standard's own value stand where it assigns one, reserve unassigned values only for conditions it has no code for, and state the fallback — a reason field distinguishing conditions that share one code, with the mapping table keyed on the pair.

**The correlation variant.** A reference the answer must echo — a request's own identifier — is a required distinction too, and it needs a carrier that is not already copied from the subject. Where every obvious field is spoken for by the lookup, the request's own timestamp plus its sender is the carrier; say so rather than inventing an element the rail lacks.

---

## 94. Rule the named rail cannot execute

**Smell.** A rule applies to every rail the document governs, and one of those rails has no field, no message or no mechanism to satisfy it.

**Instance.** "A currency conversion must name the rate source and the timestamp" applied to both rails; the card rail has no such field, its only extension field was already declared routing-only, and private fields were a non-goal. A status request was said to be keyed on "its own request reference" on a rail that has no request reference element.

**Why the existing classes missed it.** Class 24 covers vocabulary a platform lacks, but that check is aimed at a platform's mechanism names. A rail's field inventory is a different surface, and the rule reads perfectly to anyone who does not know the message definition.

**Check.** For each rule, list the fields and messages each named rail actually has. Ask whether the rule's nouns exist there. When a field is named, confirm the message definition has it, by that name — and confirm it carries the *components* the rule assumes. A reconstruction element is the trap: field 90 holds the original message type, trace number, transmission timestamp and acquiring institution, and does not hold the processing code or the retrieval reference, so a key rebuilt from it can never equal a key that includes them. Where a rule rebuilds an identity from a field, list that field's components and diff them against the identity.

**Fix.** Scope the rule to the rail that can carry it, and say what the other rail does instead — refuse the instruction, or use a mechanism the rail does have. Never name an element a rail lacks.

---

## 95. Two gates, no stated order

**Smell.** Two checks can each answer the same message, and nothing says which runs first, so the answer depends on the implementation.

**Instance.** A staleness rule rejected a message whose timestamp was too old, and the duplicate rule was supposed to answer a known key from its record. A verbatim retry repeats its original timestamp, so after the processing timeout it was refused as stale instead of being answered from the record.

**Why the existing classes missed it.** Class 70 covers precedence between two duties over one operation; this is precedence between two *gates* on one message, where each is a filter rather than a duty. Both rules were added in different rounds and neither mentions the other.

**Check.** List the gates a message passes. For each pair that can both apply, write which wins. Then check the tests: a step only proves the order if it exercises a message that both gates would claim.

**Fix.** State the order in the rule that runs first or in the one that yields, and add the test that would fail under the other order — the aged retry that must be answered from the record.

---

## 96. Step that asserts behaviour no requirement states

**Smell.** A verification step tests something the requirements never require — a binding, a refusal, an ordering — so the test is evidence for a claim nobody made.

**Instance.** A step called the edge with a certificate bound to a different participant and confirmed refusal. No requirement in the document mentioned certificates: the step had been carried since the first draft, and the readiness table cited it as the evidence for a security lens. The rule was added later, which is the fix; the class is that the test existed for two rounds as the only statement of the behaviour.

**Why the existing classes missed it.** Class 76 covers a step citing the wrong rule, and class 58 a test covering one member of a set. Both assume a rule exists. Here the step is the sole home of a behaviour, which is class 63 in the reverse direction: not a rule without a test, but a test without a rule.

**Check.** For each step, name the requirement whose clause it verifies. If no clause carries it, either the behaviour is a rule that is missing or the test is proving an implementation detail.

**Fix.** Write the requirement the step proves, or delete the step. Then re-read the readiness row that cited it: a lens citing a step with no rule is citing nothing.

**The undeliverable variant.** Some step-level claims are not missing a rule but beyond the network's ability: a step asserting that a mistyped key element is refused assumes the network can compare the message against an original it does not hold. When the step fails this test, the honest fix is to assert what actually happens and move the gap to the risk table as an accepted residual.

---

## 97. Rollout that contradicts its own rules

**Smell.** The rollout publishes fewer artefacts than the rules need, enables a mode before its control, or contains a period that violates a requirement without saying so.

**Instance.** The rollout's first step published four artefacts while the design required six, leaving the catalogue and the routing-field list unavailable at pilot. A later revision added two more artefacts and the step said "all six". FX validation was enabled after the pilot began, so a cross-currency pilot would have converted silently against a rule forbidding it. Integrity ran in report-only mode, which is the rule suspended, stated nowhere in the rule.

**Why the existing classes missed it.** Class 47 covers a count in the text disagreeing with a list in the same document. The rollout is a sequence whose completeness is defined by *other* sections, and nothing compares them.

**Check.** Derive the rollout from the artefacts the rules require: every artefact needs a step that publishes it. For each step that enables a capability, name the rule that gates it and confirm the gate is on. For any period where a requirement does not hold, find the dated exception inside the rule.

**Fix.** Publish every artefact the rules name, order a capability after its control or state the pilot's restriction, and put each temporary violation in the requirement it suspends as a dated exception ending at a recorded enforcement date.

---

## 98. Borrowed term with no gloss

**Smell.** The document uses another design's terms — a set, a cap, a phase, a named corridor figure — and a reader holding only this document cannot tell what they mean.

**Instance.** A contract document used "the trusted set", "the degraded-ordering caps", "a phase" and "the pilot corridor's cap" across eight sections. Every use was correct and every one required a second document.

**Why the existing classes missed it.** Class 30 covers a borrowed *claim* that must be cited. A borrowed *term* is cited correctly and still unreadable, because the citation does not define it.

**Check.** Collect the terms the document does not define itself. For each, ask whether a competent reader could act on the sentence without the other document.

**Fix.** Add one compact glossary paragraph: the term, its meaning in one clause, and the rule that owns it. Four terms is one paragraph and it changes the document from review-dependent to stand-alone.

---

## 99. Proposal adopted, credited to the wrong decider

**Smell.** An open question becomes a decision, and the recorded source names a decision-maker who never decided it.

**Instance.** A compliance lead's proposal on permitted FX sources was adopted as a rule, and the decision row recorded "Sponsor decision". A reviewer asked whether the sponsor had in fact decided, and the provenance had to be corrected to "Analysis, from the compliance lead's proposal". A second adoption repeated the error in the same document.

**Why the existing classes missed it.** Class 25 covers a non-claim contradicted later; this is a source column that silently upgrades an adoption into an authority. The rule is right, so nothing reads as broken.

**Check.** For every decision row that came from an open question, compare the recorded source with who actually proposed it. If the proposer is not the decider, say so.

**Fix.** Credit the proposal to its author and mark the decision as the design's adoption; where a named forum is still to ratify it, say which, and do not let the row imply a decision that has not happened.

---

## 100. Rule names an interaction with no message

**Smell.** A rule tells a party to do something conversational — query the outcome, confirm the reservation, notify the counterparty — and no message in the design carries it. The message is added in a later round, and then collides with the rules written before it existed.

**Instance.** "A timeout asserts nothing, and the counterparty resolves it by querying with the business key" stood in a contract for three rounds. When a reviewer asked which message carried the query, a status service was appended to the message surface, the catalogue and the rule that pointed at it — and it then took four further rounds to reconcile with the key rules: it was keyed like a write, its lookup could not rebuild the key, its own identity had no carrier, its processing code collided with a service the rail already had, and its answer needed a state the design did not define.

**Why the existing classes missed it.** Class 63 covers a rule living in running text; here the rule is in a requirement. Class 89 covers a read keyed like a write. Both are the consequences. The cause is an interaction named in a sentence with nothing behind it, which no check asks about because the sentence is normative and grammatical.

**Check.** For every sentence telling a party to query, notify, confirm or resend, find the message that carries it. Then check the message against the whole model before adding it: what keys it, where its identity lives, whether it duplicates an existing service on that rail, and what it answers in each state.

**Fix.** Either build the message with all four answered in the same edit, or remove the instruction from the rule and let the owner of the interaction carry it. An instruction deleted is cheaper than a service added.

---

## 101. One field, two duties

**Smell.** A message field is required to carry the original's value for a lookup and the message's own value for its own identity, and it cannot hold both.

**Instance.** A status request must copy the original's processing code so the lookup can rebuild its key, and must carry the status service's own processing code so the rail can select the service. Field 3 held one value, so the original's code had nowhere to travel — and the test asserting that the processing code kept the two keys apart was asserting the opposite of the copy rule.

**Why the existing classes missed it.** Class 94 covers a rule the rail cannot execute; here the rail can, and the field is simply spoken for. The collision is between two requirements added in different rounds, each correct alone.

**Check.** List every field a rule requires a message to carry, and for each ask whether the same field is already required for something else by another rule. A copied element and a selector cannot share a field.

**Fix.** Resolve one side from state the network already holds, or move that side to a field the rule names. State which side was resolved and how, so the test can assert the resolution rather than the copy.

---

## 102. Key with no consumer

**Smell.** The document defines an identifier as a key for a message, and no rule ever deduplicates against it or consumes it.

**Instance.** A status request was given "its own key" in the key rule, while the rule governing status answers said the request is never answered from the idempotency record, never records and never consumes a key. The key had no reader, and the tests written for it proved nothing.

**Why the existing classes missed it.** Class 86 asks whether the duplicate rule outlaws its own retry, and class 89 whether a read is keyed like a write. This is the leftover after both are fixed: an identifier still called a key when nothing uses it.

**Check.** For every key the document defines, name the rule that reads it. A key with no reader is a correlation reference, and calling it a key invites rules that assume deduplication it does not have.

**Fix.** Either give the key a consumer or rename it as a correlation reference carried for the response, with its carrier and its round-trip stated.

---

## 103. State described, answer undefined

**Smell.** A rule says a message arriving in some state is "answered against that record" or "handled from that state", and never says what the answer is.

**Instance.** An original accepted but not yet committed was declared to count as a record held, so a reversal arriving during processing was "answered against that record rather than treated as unmatched". Three outcomes were available — apply after commit, hold until commit, refuse as in flight — and the rule chose none, while the test asserted nothing specific.

**Why the existing classes missed it.** Class 68 covers a consequence that changes nothing, and class 72 a refusal with no continuation. This is a state with a message in it and no defined answer: the sentence reads as a decision because it is decisive in tone.

**Check.** For every state a message can arrive in, write the answer as a code and an effect. If the sentence does not yield a code, it is not yet a rule.

**Fix.** Choose one outcome, say what the sender is told and what is or is not recorded, and move the alternatives into the decision row where the rejected ones belong.

---

## 104. Parameter valid per scheme, artefact published per version

**Smell.** A value must be legal in every environment that declares it, and the artefact carrying it is published once per version rather than per declaration.

**Instance.** A status service was to be selected by a processing code "the declared scheme leaves unassigned", while each participant declares its own scheme and version and the catalogue publishes one code per rail version. A value unassigned in one scheme may be assigned in another, so one published code could be illegal for half the participants.

**Why the existing classes missed it.** Class 93 covers a distinction with no carrier; here the carrier exists and its values are environment-dependent, which is a property of the publishing model rather than of the field.

**Check.** For every value the document requires to be free, legal or unassigned, ask in which scope that is true, and whether the artefact that publishes it is scoped the same way.

**Fix.** Require the value to be legal in every scope the artefact serves, or publish the value per scope and let the declaration select it. Name the fallback for the case where no common value exists.

---

## 105. Self-declared authority

**Smell.** A rule checks a party's entitlement against a claim the message itself makes, rather than against a record the network holds.

**Instance.** A contract let "a forwarding institution send a message that names the acquirer it forwards for", and ran the entitlement check "against that named acquirer". Any participant could call itself a forwarder for a competitor and pass: it could then record a block under the competitor's key, or read its payment status. The check compared the message with itself.

**Why the existing classes missed it.** Class 92 asks who may write a record against a key; here the answer was "anyone who names it". Class 48 asks whether a rule has an owner. Neither asks whether the authority the rule checks is asserted by the message or recorded by the system.

**Check.** For every entitlement, name the record that holds it. If the message supplies the fact the check tests, the check is empty.

**Fix.** Require a recorded binding — a registry field, a certificate, a role assignment — and check the message against it. Where the binding genuinely cannot be recorded, say that the authority is self-asserted and name who verifies it and when.

---

## 106. One rule, two dispositions

**Smell.** A rule states two incompatible outcomes for the same event, usually after a later sentence was added to soften it.

**Instance.** A recorded block was "terminal for the key until the record lapses", and three sentences later "recoverable: its code permits a resubmission and leaves the key unconsumed". Both cannot hold. The test suite, following the first sentence, would fail; a reader following the second would build a retry path the rule forbids.

**Why the existing classes missed it.** Class 27 covers two rules blocking each other. This is one rule disagreeing with itself, which survives every citation check because the id is right and each sentence reads well alone.

**Check.** Read each rule's sentences as a list of dispositions. A single event must have one, and a sentence that softens an earlier one is a second rule trying to get out.

**Fix.** Choose the disposition, delete the other, and move whatever it protected into the case that needs it.

---

## 107. Remedy requiring an action the message type never performs

**Smell.** A refusal tells the sender to retry, resend or resubmit, and the message that triggered it is one a sender does not retry.

**Instance.** A reversal arriving while its original was in flight was answered "resend after the commit". A reversal **advice** is a notification that the acquirer has already reversed on its side; an acquirer does not retry a business answer. The advice was never resent, the original committed, and the race the rule existed to close reopened.

**Why the existing classes missed it.** Class 72 covers a refusal with no continuation, and this refusal had one. The continuation was specified, correct, and unused.

**Check.** For every remedy that names an action, name the message type and ask whether that type retries in practice. An advice, a notification and a report are one-shot.

**Fix.** Make the state change instead of asking for a retry: record it, apply it at the next opportunity, or hold the original. Where the remedy must be a resend, restrict the rule to the message types that resend.

---

## 108. Exemption that swallows more than intended

**Smell.** A rule exempts something from "this check", and the check covers more than the sentence's subject.

**Instance.** A status request was exempted from a rule whose opening sentence covered both the size limit and the staleness bound. Written as "exempt from this check", the exemption dropped the size limit too — a control nobody intended to relax, on a message that can still be large.

**Why the existing classes missed it.** Class 25 covers a non-claim contradicted later; here the claim is an exemption, which reads as a narrowing and is not.

**Check.** For every exemption, list the checks the rule it names actually contains, then say which of them the exempted case must still pass.

**Fix.** Exempt the specific check, not the rule: "exempt from the staleness part of this check; the size limit still applies."

---

## 109. Answer that leaks existence

**Smell.** A refusal and an "I have nothing" answer differ, so a party that should not be entitled can test which subjects exist.

**Instance.** A status request from an unentitled participant was refused; the same request for a key the network did not hold was answered "unknown". The pair told an outsider which keys exist. The oracle is cheap, needs no exploit, and survives authentication because the prober is a participant.

**Why the existing classes missed it.** Class 48 asks whether the rule has an owner and class 92 who may write. Neither asks what the *unsuccessful* answer reveals.

**Check.** For each privileged read, compare the answer for "not yours" with the answer for "not there". They must be the same answer, and the same on the wire: same shape, same timing, same correlation echoed.

**Fix.** Answer both with the same "unknown" outcome and log the refusal separately. Where the two cannot be made identical, say the leak is accepted and bound it.

---

## 110. Answer superseded with no reporting path

**Smell.** A party is told one thing and the state later becomes something else, with no message to tell it so.

**Instance.** A deferred-mode acknowledgement asserted acceptance into a netting set. A reversal arrived while the original was in flight, and the original was then refused at commit. The sender had been told the payment was accepted and was never told otherwise.

**Why the existing classes missed it.** Class 24 covers two sources of truth in the document; this is one truth that changed after being reported, which needs a second report and not a corrected paragraph.

**Check.** For every state a participant is told about, ask what happens if the state changes afterwards, and which message carries the change.

**Fix.** Either state that the first answer is provisional and name the message that supersedes it, or refuse to give the answer until the state is settled. A participant that cannot learn the change will act on the old answer.

---

## 111. Atomicity unstated between a check and its record

**Smell.** A rule checks one fact and writes another, and nothing says the two happen together.

**Instance.** A reversal was recorded only if its original had not yet committed, and the original was refused at commit if a record existed. Between the check and the write, the original could commit: the reversal was then recorded against a settled payment that nothing refused.

**Why the existing classes missed it.** Class 70 covers precedence between duties; class 26 covers an impossible mechanism. This is a race between two writes in a rule that reads as atomic because it is one sentence.

**Check.** For every rule that reads a fact and writes a consequence, name the transaction. If the document has no transaction concept, the rule is a race with a window you cannot size.

**Fix.** Require the read and the write to be one transaction on the key, and write the test as a race rather than as a sequence.

---

## 112. Bare id where a foreign rule was meant

**Smell.** A citation intended for another design is written as the local document's id, so it resolves to an unrelated rule in the same file.

**Instance.** A rule about what happens when a reversal meets a settled payment cited "(R11)". R11 in that document was the FX rule; the intended rule was the access design's R11 on compensating obligations. The citation audit passed — the id exists — and only a reviewer who knew both documents caught it.

**Why the existing classes missed it.** The repair-order pitfall warns that a checker greps `R\d+` and misreads `CODE-Rn` in steps. This is the inverse and worse: a foreign rule written bare always resolves, so no audit can fail.

**Check.** For every citation, ask which document owns the rule. An id without a code prefix is this document's; if the sentence describes another design's mechanism, the prefix is missing.

**Fix.** Qualify every foreign rule with its document code, in the requirement and not only in the running text, and re-read the sentence to confirm the local rule it now names is not the one doing the work.

---

## 113. One remedy for several message types

**Smell.** A rule states one consequence for a set of message types whose mechanisms differ.

**Instance.** "Where the original has already committed, the message must be applied as a return." A return is applied as itself, a reversal becomes a compensating obligation, and a cancellation request is declined and records nothing. One sentence covered three mechanisms and was wrong for two.

**Why the existing classes missed it.** Class 94 covers a rule the rail cannot execute; here every rail can, and the message types diverge from each other. Class 23 covers a missing field, not a missing branch.

**Check.** For each rule that quantifies over message types, write the consequence per type. Where they differ, the rule has branches it has not written.

**Fix.** State the branch per type, in the rule rather than in a table, and test one step per branch.

---

## 114. Direction asymmetry on an interaction

**Smell.** The design gains a message it *originates*, and every rule written about that interaction describes the participant's direction only: the key, the identity, the integrity, the acknowledgement and the delivery failure are all unaddressed.

**Instance.** A refusal that replaced an acceptance was to be pushed to the participant. The message surface had no push, then had one with no rule; the push had no correlation, no generated `MsgId`, no integrity obligation in the reverse direction (the integrity rule covered messages participants send), and no statement of what happens when delivery fails or the acknowledgement never comes — while the sender could act on the acceptance it had been given.

**Why the existing classes missed it.** Class 100 asks whether a named interaction has a message. This is the next question: whether the message, once it exists, has the properties every message in the other direction already had.

**Check.** For every message the design originates, check the five properties the inbound rules assume: a key or correlation, an identity the receiver can verify, integrity in the receiver's direction, a delivery-failure path, and an acknowledgement with an outcome for silence.

**Fix.** Mirror the inbound rules explicitly, naming the reverse direction in the rule that carries the integrity or identity duty, and specify retry with a limit and a terminal state.

---

## 115. Two services sharing one message definition

**Smell.** A published catalogue identifies a service by its message definition, and two services use the same one.

**Instance.** A catalogue entry was "the message definition, or the message type with the processing code". A network-originated status report shared `pacs.002` with every ordinary answer, so two entries claimed the same definition and a reader could not tell which the participant was receiving.

**Why the existing classes missed it.** Class 92 asks what is keyed; here the published artefact has no discriminating field, so the collision is in the catalogue rather than in a key.

**Check.** For every service, ask whether its identifier is unique across the set. Where a definition is shared, name the element that distinguishes the services — a reason code, a processing code, a direction.

**Fix.** Extend the identifier to carry the discriminator, and publish the discriminating code in the table that holds codes.

---

## 116. Steps that assert one thing twice

**Smell.** The verification plan grows by adding a step for each new angle on one behaviour, so two steps test the same outcome in different words.

**Instance.** A plan reached ninety-odd steps partly by re-testing the push fallback: one step withheld an acknowledgement and confirmed the retry, another withheld it and confirmed the status answer still reported the refusal. Two steps, one assertion, and a plan that is harder to audit than the rules it proves.

**Why the existing classes missed it.** Class 58 covers a step testing one member of a set; class 96 a step with no rule. This is a step with a rule, a test and no unique coverage.

**Check.** For each step, name the assertion no other step makes. If you cannot, the plan has duplicate evidence.

**Fix.** Merge the duplicates and keep the one that fails most informatively; where two angles are genuinely needed, make them one step with one outcome.

---

## 117. Stale citation after a spine renumber

**Smell.** The scope document is regrouped, split or reordered, and every reference in the running text, step tag, readiness cell and caption still names a rule that exists.

**Instance.** A thirty-nine-rule spine regrouped into eight sections. Every number moved; the running text held 161 references to them, all of which resolved. A readiness row cited the capacity rule for a custody inspection, a step cited the supervisor-failover rule for a site-loss drill, and a rollout gate named two steps that were, after the split, the bootstrap check and the identity detector. No gate failed, because nothing was broken except the meaning.

**Check.** Build the map between the two numberings by matching rule texts, assert it is a bijection, and then read every reference at its new target. A count of references is preserved by a permutation and proves nothing. `scripts/audit_scope_align.py` proves the mechanical half; the semantic half is reading the one line of context either side of each citation.

**Fix.** `scripts/remap_scope_refs.py` with a snapshot of the tree: it remaps the spine's running text, every sibling's coded citations and reports the paragraphs it cannot classify. Then re-read the readiness cells and step tags, because those are summaries and the map cannot tell you the subject moved with the number.

**Why the existing classes missed it.** Class 112 is a bare foreign id resolving locally; this is every id resolving and landing one rule away. Class 24 is a duplicate obligation; this is a correct obligation cited at the wrong address. The audits check resolution; a renumber preserves resolution.

---

## 118. Figure label authored in an older numbering

**Smell.** A figure carries rule tags (`tag: "R23"`, `lock (R23)`), and the document has been renumbered since the figure was drawn.

**Instance.** Two bring-your-token figures labelled the settled node `R5`. Under a mechanical pass that became `R10`, "both rails must produce the same payment for the same corridor" — a rule with nothing to do with a settlement node. The labels had been authored two renumbers earlier, so some mapped correctly (the attestation pin landed on the right rule) and one did not, which is what makes a mechanical pass so convincing.

**Check.** For each labelled node, read what the node does and name the rule that states it in the *current* numbering. Then compare the caption's list to the labels actually drawn: a caption that names a rule the figure does not show is the same defect from the other side. `audit_scope_align.py` reports the drawn set against the caption.

**Fix.** Relabel by meaning, rebuild the figure through the diagram tool, re-export the image, and rewrite the caption to the labels drawn. Do not map figure labels; a figure is a claim, not a citation.

---

## 119. Doubled target path from a greedy rebuild

**Smell.** A link's URL names its target file twice: `…/01-production-scope.md01-production-scope.md#r7`.

**Instance.** Fifty links, created in one pass by rebuilding `[SCP-Rn](../…/01-production-scope.md#rn)` from a pattern that captured `[^)#]*01-production-scope\.md`. The capture included the filename, the rebuild appended it again, and the result resolved in no renderer. Display and anchor agreed, so the consistency check passed.

**Check.** After any programmatic URL rebuild, search for the doubled filename. Then run the whole-set lint: a path that does not resolve is the one defect a link checker does catch, which is why this class is cheap to catch and expensive to miss.

**Fix.** Capture the directory only, append the filename exactly once, and assert the doubled form appears nowhere before finishing.

---

## 120. Renumber creates a self-reference

**Smell.** A rule cites its own number: "the member renews under R18" inside R18, or "the alarm, the escalation and R34's halt" inside R34's successor.

**Instance.** An admission rule said the session credential "renews under R3", where R3 was the renewal rule. A regroup moved the renewal rule to R18 and the admission rule to R17, and a pass that mapped requirement bodies as well as the running text rewrote the cross-reference to `R18` — inside R17, correct — while a second pass mapped it again to the rule that used to be R18. The result cited itself and read perfectly.

**Check.** After any renumber, scan every requirement body for its own number. A self-reference is almost never intended, and it is invisible to an id-existence audit.

**Fix.** Map requirement bodies once, at most, and only if the author has not already done it: the person who regrouped the spine usually renumbered the internal references in the same pass. Then read each one.

---

## 121. Regroup pastes back a sentence a previous round deleted

**Smell.** After an external edit of the spine, a defect that was fixed two rounds ago is present again, wearing the new numbering.

**Instance.** A reviewer had required that a duplicate exception be stated once, and the second of the two sentences kept. A regroup, authored from a copy older than that fix, restored both sentences with the numbers updated: the duplicate looked freshly written and internally consistent.

**Check.** Diff the spine against your last snapshot after any external edit and disposition every line that came back. A returning line is either a deliberate re-instatement or a lost fix, and only the author can say which.

**Fix.** Re-apply the earlier disposition, say in the round report that the fix had been lost, and do not re-derive the reasoning from scratch — the citation for the original decision still stands.

**Why the existing classes missed it.** Class 20 is an insert that leaves both sentences; this is a *file* that replaced a newer version with an older one, so the defect arrives without an edit to review.

---

## 122. Split treated as a renumber

**Smell.** One requirement carries three obligations on three actors, so it is split into three — and every citation of the old rule is remapped mechanically.

**Instance.** An access design's rule for a provider outage carried the control plane's credential extension, the registry's refusal past the cap, and the break-glass admission. Split into three rules and regrouped, the numbers after it moved as well. A mechanical pass would have sent all six citations of the old rule to the extension, including the two that meant the break-glass and the one step that meant the cap — every one resolving, none correct. The pairing is not a bijection, so the tool refused it, which is the only reason the mistake was not made.

**Check.** Before remapping, ask whether the old rule became one rule or several. If several, the map has no answer for the split source: read each citation of it and decide which new rule it meant. Name the *shift* of the untouched rules explicitly, and let the tool apply only that.

**Fix.** `remap_scope_refs.py --map "22:25,23:26,..."` for the shift, then hand-re-point the split rule's citations, add the new rule to the steps that prove it, and give any new rule its own assertion — a split rule is a new rule, and a new rule with no test is the defect class 1 returns to.

---

## 123. A branch test that depends on an unstated relation between two parameters

**Smell.** A decision table has a band, a middle case or an overlap between two limits, and the steps exercise it — but no rule states the relation that makes the band non-empty. The band exists only if the parameter someone provisions happens to sit on the right side.

**Instance.** A contract had two limits on one instruction: a pilot exception's value limit and a degraded per-instruction cap. R38 answered per band — above the pilot limit, rejected; refused by the cap and at or below the limit, not settled; above the cap in normal ordering, settles — and four steps sent "an instruction above the degraded cap but at or below the exception's limit". Nothing said which limit was larger. Had the exception been recorded below the cap, the band would have been empty, the cap's not-settled answer could never have been given while the window was open, and those four steps would have been unexecutable. The same document had the mirror defect two rounds earlier: it required the limit to sit **at or below** the cap, which made a branch unreachable rather than contingent. Requiring the opposite relation, and testing it, was the fix.

**Check.** For every band, middle case or overlap a step exercises, find the relation that makes it reachable. If no rule states it, the step is a wish: it passes only under a provisioning nobody has required. Then ask the mirror question — does a stated invariant make any branch unreachable? A relation that closes a branch is as bad as one that leaves it empty.

**Fix.** State the relation in the rule that owns the parameters, choose the direction deliberately, and say which answer each value produces in the other direction. Give it a decision row with the alternative (`a limit at or below the cap, which shadows the cap's not-settled answer during the pilot`) and a step that checks the recorded values satisfy it — provisioning that breaks the relation must fail a test, not silently disarm four others.

---

## 124. Two attributions merged into one clause

**Smell.** A sentence cites two rules for one claim and no longer parses: "at the conversion rate that rule requires, with the rate its source and timestamp named as R32 requires". Each citation was correct on its own; the merge produced a clause that says both and states neither.

**Instance.** An aggregate's conversion was attributed to the conversion-rate rule of an interface contract, which only requires a payment to name its own rate source, rate and timestamp. The rule that records the aggregate converted nothing. The sentence survived a review because every id in it resolved.

**Check.** Read the clause aloud. If it carries two verbs of attribution ("requires … named as … requires") it is two claims wearing one sentence. Then read each cited rule: does it carry *this* claim, or a neighbouring one?

**Fix.** One owner per clause. Cite the rule that computes or defines the quantity, and let the rule that names a rate keep its own duty in its own sentence or not at all. Where the second attribution was load-bearing, add the missing duty to the owning document's change request rather than keeping a citation that implies it exists.

---

## 125. A gate clause the owning rule does not carry

**Smell.** A gate requires another document to "state" something, and the owning rule states part of it — or states it only in running text. The gate reads as a formality while the claim it protects has no owner.

**Instance.** A gate required the scope to record the rolling-hour aggregate "per participant across corridors together with the rule that converts it". The scope's rule bound the cap below four members and said nothing about the aggregate; the aggregate — its figures, its per-participant basis and its conversion — existed only in the scope's running text. The contract's own rule answered instructions against that aggregate, so its answer rested on running text in another document.

**Check.** For each clause of each gate, open the owning rule and find the sentence. A clause that appears only in the document's running text, a table row or a decision row is not in force: it is an orphan rule with a change request attached. Quote the sentence in the round report, or record the clause as open.

**Fix.** Keep the gate and name the missing clause precisely, because that is what the change request is for. Do not re-derive the citing document's rule to match the other document's running text, and do not downgrade the gate to a note: the citing rule's answer is only as strong as the clause it defers to.

---

## 126. A new rule with no decision row and no risk row

**Smell.** A rule is added to settle a precedence, a relation or a new mechanism — and the tables that explain *why this shape* and *what happens when it fails* are not extended. The rule reads as obvious in place, which is exactly why nobody asks why it is there.

**Instance.** A band rule and a pointer convention were both added to a contract. Neither had a decision row, so a reader could not see the rejected alternative (a limit at or below the cap; a copied value in the parameter table). Neither the relation nor the convention had a risk row, so nothing named what happens when the other document changes the value the rule was written against.

**Check.** For every added rule: which decision row chose this shape, and which risk row names its failure? A rule with neither is a rule whose author has not yet said what they rejected.

**Fix.** Add the decision row with the alternative you rejected and its cost, and add the risk row with a detection that a real step performs (class 127). Both are cheap; both are what the next reviewer reads instead of re-deriving the rule.

---

## 127. A risk row whose detection names a step that does not perform the check

**Smell.** A risk row's detection column cites a step, and the step checks something adjacent — presence rather than match, existence rather than version.

**Instance.** A risk row said a version comparison at the parameter table's review would notice a changed cap, and cited the step that reads the parameter table. That step confirmed every pointer had a version; it compared nothing. The mitigation was a sentence, not a check.

**Check.** Read the cited step as an instruction and ask what it would print when the risk fires. "The pointer exists and has a version" does not fire on a pointer whose version is stale. Then either extend the step or change the detection.

**Fix.** Extend the step so it performs the comparison the row claims — "compare each pointer's version with the version this contract was written against, so a changed cap is noticed" — and keep the row's wording as a description of what now happens.

---

## 128. A recovery instruction that holds a parameter after it has lapsed

**Smell.** A rollback or recovery path says to "hold the limit", and the limit expires, changes or exists only in a state the recovery path is not in.

**Instance.** A rollback rule held "the pilot exception's value limit". That limit lapses at the enforcement date by the same document's own rule, and a code-table or version change can trigger the rollback afterwards. After the window closed the instruction held something that no longer existed; in normal ordering there was nothing to hold at all.

**Check.** For every parameter a recovery path names, ask in which state it exists. Then ask whether the trigger can fire outside that state. Any parameter with an expiry, a phase or a scope narrower than the trigger's is a recovery instruction that becomes an instruction to do nothing.

**Fix.** Name the value in force per state: "the pilot exception's limit while its window is open; once it has closed, the degraded caps while the trusted set is below four, and nothing otherwise, because no value limit binds in normal ordering." Then make the test run both phases — a step that only exercises the window proves half the rule.

---

## 129. A definition that cites itself

**Smell.** A glossary or Terms paragraph defines a term by pointing at "the caps this document's Terms already defines", from inside the Terms paragraph, or a rule defines a quantity as "the value the parameter table states" while the parameter table's own row says "the value R14 states".

**Instance.** A Terms section said the two limits are "the degraded caps this document's Terms already defines" — one sentence after defining them. A reader following the pointer lands where they started.

**Check.** Follow every definitional pointer. A pointer that returns to its own origin, or that forms a cycle of two, is a definition that no reader can resolve.

**Fix.** Say "defined above", or name the rule that defines it. A definition earns a citation only when the defining rule is in another rule, and then the citation must be to a rule, never back to the paragraph.

---

## 130. A change request whose owning rule moved

**Smell.** A gate names a rule and a change-request id, and the sibling regroup moved the rule — so the gate owns one rule while citing another, and the request id encodes the old number.

**Instance.** A gate owned "ACC-R3" with `CR-ACC-3` and listed three clauses. The access design regrouped, the duplicate rule became ACC-R4, and the document's own R13 cited ACC-R4 for the one-transaction clause while the gate still named ACC-R3 — so the gate owned a rule that no longer carried the clause it was protecting.

**Check.** After any sibling regroup, re-read every gate row: does the number in the link, the number in the request id and the rule the citing document quotes all point at one rule? Then confirm the rule still carries *every* clause the gate lists, not just the first.

**Fix.** Move the gate row to the rule's new number, renumber the request with it, and record the retirement in one line under the table — `CR-ACC-3 is retired in favour of CR-ACC-4`. A change request is an external commitment; silently re-pointing the row leaves the request open against a rule nobody is changing.

## 131. A grouped verification plan whose titles have drifted from their steps

**Smell.** The plan is split into themed groups, and the groups were authored once and never revisited while steps were inserted, split, retagged and moved. A title names a subject whose steps left the group rounds ago; a group carries four subjects under one heading; a reviewer looking for the tests of a rule group he has just read has to search the whole plan. The audits stay green, because every step still has a tag and every rule still has a step.

**Instance.** Thirteen groups over 146 steps, where "Who may ask, and the reversal race" held three status-answer steps and none of the race steps, and "The catalogue, the caps and the parameter table" held the caps and three catalogue steps.

**Check.** For each group, list the first tag of each step and compare it with the rules in the group's title. Any group whose steps carry tags from more than one rule group is a drift. Also check that each group is a consecutive run of step numbers: a gap means steps were appended elsewhere.

**Fix.** Regroup onto the requirement groups themselves, in their order and under their titles, so the plan pairs one-to-one with the section it tests. Renumbering is then usually right, and it is cheap only if you find the four things that cite a step number: cross-references inside step text ("the `0400` of step 57"), prose in risk and gate rows, the readiness rows' step lists, and the coverage matrix. Remap all four in the same pass, sort each readiness list ascending, and regenerate the matrix last. Verify the step texts are a multiset match against the pre-round snapshot: a renumber that also rewrites a step is a silent content change.
