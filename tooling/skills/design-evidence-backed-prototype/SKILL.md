---
name: "design-evidence-backed-prototype"
description: "Design, implement, and evaluate a prototype whose claims must survive review. Use for protocol evaluations (network overlays, transports, distributed systems), solution evaluations (DLT, platforms, products), methodology evaluations (processes, frameworks, governance models), or mixed prototypes. Covers framing the decision, claim and validity model, coverage matrix, harness or case protocol, campaign zero, evidence register, grades, contradictions, negative results, and the coverage wishlist. Includes network overlay lessons, a DLT solution checklist, methodology guidance, templates, and a scaffold."
version: 1
created: "2026-10-29"
updated: "2026-10-29"
---
# Design and evaluate an evidence-backed prototype

## When to Use

Use at the start of a prototype whose output is a decision, not a demo. The object under test can be:

- a **protocol** or mechanism, such as a network overlay, transport, traversal method, or distributed-systems algorithm;
- a **solution**, such as a DLT platform, product, architecture, or service;
- a **methodology**, such as a process, framework, governance model, security method, or delivery method;
- a **mixed prototype** that contains more than one of those.

Typical triggers: several candidate technologies, uncertain production requirements, a need to compare options fairly, a testbed or case study that must produce defensible evidence, or a write-up a sceptical reader will audit. Also use when inheriting a prototype and asked what to test next, why a result is not trusted, or what coverage is missing.

Do not use for a production implementation plan, a pure literature review, or a UI prototype whose only test is whether it renders. Use the evidence-backed report review skill when the prototype already has a report and an evidence register to audit.

## Choose the evaluation family

The method stays the same. The unit of evidence, the threats to validity, and the coverage axes change.

| Family | Object under test | Unit of evidence | Typical evidence | Main threat |
| --- | --- | --- | --- | --- |
| Protocol | Mechanism, path, transport, algorithm | Run, packet, state transition, failure mode | Testbed run, packet or state capture, counterfactual comparison | Layer and trigger drift, fault not reached, environment not representative |
| Solution | Architecture, transaction, asset, platform, product | End-to-end scenario, threat model, operational run | Testbed, benchmark, security review, failure drill, cost model | Workload not representative, trust boundary unclear, scale and operations untested |
| Methodology | Process, framework, decision method, governance | Case, decision, artifact, observation, interview | Controlled before-and-after, case study, artifact walkthrough, coded interviews | Construct validity, bias, confounders, small sample, adoption not measured |
| Mixed | More than one | Split by claim | Separate protocol, solution, and methodology claims | Using one family's evidence to support another family's claim |

Write the family down before designing the matrix. A mixed prototype must label each claim with the family that can support it. A protocol benchmark does not establish a methodology's adoption, and a case study does not establish a protocol's throughput.

## Start here

Create the evidence skeleton before the first build:

```bash
python3 scripts/scaffold_prototype.py ./my-prototype --name "My prototype" --kind protocol
```

`--kind` accepts `protocol`, `solution`, `methodology`, or `generic`. Fill `docs/00-charter.md` and `docs/01-coverage-matrix.md` before writing code. The scaffold creates the charter, coverage matrix, evidence register, failure and defect registers, decision record, scope table, coverage wishlist, and family-specific runbook.

## Coverage is a claim, not a run count

Coverage means every material claim has a row, every material gap has a wishlist item, and the page states what the prototype does not prove. Do not claim coverage of the problem. Claim coverage of the evidence, and name the boundary: objects, populations, environments, perturbations, layers, and repetitions.

A three-peer testbed can choose an architecture and eliminate options. It cannot size one. A single case can show a method is usable. It cannot show it generalises. Write that boundary down before the first run.

## Evidence model

### Claim types

| Claim type | Question | What counts as evidence | Main validity threat |
| --- | --- | --- | --- |
| Mechanism or causal | Does X cause Y, and why? | Controlled perturbation, state or artifact inspection, counterfactual | Confounder, wrong layer, fault not reached |
| Comparative | Is A better than B for this decision? | Same lifecycle, identical arms but one variable, alternating order | Unfair framing, different conditions, one arm measured at a different layer |
| Performance or capacity | How much, how fast, at what tail? | Load generator with headroom, repetitions, percentiles, spread | Harness bottleneck, mean-only, unrepresentative workload |
| Security or assurance | What can go wrong, and what stops it? | Threat model, attack surface, key custody, negative tests, audit | Missing threat, trust boundary, test-only shortcut |
| Operational | Can it be run, recovered, revoked, and audited? | Runbook, drill, failure injection, incident trace, cost | Happy-path-only, undocumented manual step |
| Governance or economic | Who decides, who pays, who is accountable? | Simulation, case study, contract or policy analysis | Incentive assumption, missing stakeholder, unmeasured cost |
| Methodology or process | Does the method improve the decision or outcome? | Controlled before-and-after, case study, coded observation, artifact walkthrough | Construct validity, bias, sample, adoption |

### Validity

Check all five for every load-bearing claim.

| Validity | Question | Typical guard |
| --- | --- | --- |
| Construct | Does the measure stand for the claimed concept? | Define the construct, use more than one indicator, separate mechanism from outcome |
| Internal | Is the cause the thing you changed? | Baseline, one variable, reachability check, control arm, alternate order |
| External | Does it hold outside the test setting? | Scale points, multiple hosts or cases, representative workload, commercial conditions |
| Conclusion | Is the inference justified by the data? | Repetitions, range and tail, contradictions kept, negative results |
| Reliability | Can another person reproduce it? | Frozen harness or case protocol, raw evidence, reset, revision IDs |

### Grades

Define the grade scale before the first run. The scale is about the finding, not the run.

| Grade | Meaning |
| --- | --- |
| A | Controlled perturbation or comparison, mechanism confirmed at the claimed layer, with a valid instrument |
| B | Baseline or observational evidence, mechanism confirmed, no controlled perturbation |
| C | Limited by a harness defect, confounder, contradiction, or incomplete run |
| D | Desk evaluation from specifications, literature, or expert judgement. No run or case |

For a methodology, an A can be a controlled before-and-after with a comparison group and a confirmed mechanism at the decision or artifact level. For a solution, an A needs the trust boundary and the failure mode actually exercised, not just the happy path.

## Implementation rules

- Build vertical slices. For a protocol: identity, relay, direct attempt, application flow, recording. For a solution: identity, asset or transaction, policy, failure path, audit. For a methodology: recruitment, baseline, intervention, observation, coding.
- Instrument before optimising. A faster path, a cheaper transaction, or a smoother workshop with no trace is not evidence.
- Keep environment and condition in configuration, not code comments or facilitator memory.
- Treat reset as a feature. A reset that needs a container restart, a manual cache flush, a retrained team, or a peer reinstall is a lifecycle constraint and belongs in the findings.
- Make perturbation a first-class command with a reachability check: a fault injector for a protocol, a load or failure drill for a solution, a protocol deviation or workload change for a methodology.
- Version the harness or case protocol and the candidate separately. A result is tied to both revisions.
- Keep raw evidence and the run record together. If the raw record is lost, the figure is a memory, not a measurement.
- Add audit, revocation, and governance paths before the happy path is polished. They decide whether the prototype is admissible.
- For a methodology, record fidelity: what was actually delivered, by whom, to whom, and how it differed from the protocol.
- For a solution, record the trust boundary: what is trusted, who can change it, and what a test-only shortcut hides.

## Procedure

1. Write the decision first. Name the choice, the reader, the evaluation family, the constraints, the non-goals, and the conditions that would change the decision. If the decision is not written down, stop and write it.
2. Define the evidence model. List the hypotheses, the claims each needs, the claim types, the conditions or cases that would settle them, the measurement layer and start/end triggers, the verdict vocabulary, the grade scale, and the validity threats.
3. Build a coverage matrix. Cover lifecycle stages, conditions or populations, perturbations, measurement layers, scale points, and repetitions. Mark planned, run, invalid, pass, fail, and unmeasured.
4. Define the capability spine or intervention protocol. For a protocol or solution, build the smallest end-to-end path that exercises the claim. For a methodology, write the case protocol, the intervention, the observation, and the coding or decision rule.
5. Build the harness or case protocol as a product. It needs deterministic setup, a clean reset, independent perturbations, proof the perturbation reached the condition, observability at the claimed layer, raw capture, and a frozen revision.
6. Prove the baseline before perturbing. Record the baseline definition, one successful end-to-end case, the state that must be clean, and the label from the system or the case record rather than from the perturbation.
7. Run campaign zero as a harness or pilot case, not a result. Use it to find missing readiness checks, unreachable perturbations, label drift, timer mistakes, and sample or generator limits. Fix, freeze, then start campaign one.
8. For every run or case, record the question, condition, perturbation, metric and layer, triggers, verdict and bound, caveat, grade, and raw evidence. Keep invalid runs and negative cases. They explain why later evidence disagrees.
9. Analyse in this order: baseline or pre-intervention subtraction, layer and trigger check, perturbation reachability, construct check, contradiction handling, outlier and timeout handling, capacity versus mechanism, then the decision.
10. Decide at the strength the evidence supports. Separate mechanism from capacity, path from payment, and protocol from methodology. If a reason loses its evidence, say whether the decision survives on the others. Write the decision record with chosen and rejected options and revisit triggers.
11. Write the public or reviewer-facing document from the evidence register, not memory. Every figure or finding carries its condition, family, and grade. State what the prototype does not prove. Keep negative results and invalid runs.
12. Review before release. Trace every claim to a row or mark it unverifiable. Check counts, verdicts, grades, and defect counts. Run the documentation checker and anonymity sweep. Re-run or re-check the load-bearing claim. Then write the production-pilot or adoption plan and the coverage wishlist.

## What to add earlier

### Protocol evaluation

- Two hosts and independent failure domains. Two processes on one host are not redundancy.
- Loss and reorder, not only delay. A TCP relay under loss is a different failure mode.
- Proxy-only with UDP blocked. A proxy that leaves UDP open does not test a proxy-only participant.
- Scale points at 10, 25, and 50 participants. Three peers can choose an architecture and cannot size one.
- Commercial firewall and DPI. An open-source classifier is a candidate, not the participant's appliance.
- A soak run. Rekey, reconnect, and memory growth do not appear in a short scenario.
- Payment or outcome-level recovery, not just path change.
- Identity, revocation, and audit from day one.

### Solution evaluation

- The trust boundary and who can change it.
- Consensus, finality, partition, node failure, and reorg behaviour.
- Key custody, rotation, recovery, and revocation.
- Asset or transaction lifecycle: mint, transfer, burn, replay, double-spend, idempotency.
- Smart-contract upgrade, access control, invariants, and audit.
- Privacy and data residency, including metadata.
- Bridge and interoperability atomicity.
- Load generator headroom and a representative workload.
- Governance, dispute, disaster recovery, and upgrade.

### Methodology evaluation

- A comparison group, or a pre-registered single-case protocol with an explicit counterfactual.
- Baseline before the intervention.
- Fidelity: what was delivered, by whom, and how it differed.
- Sampling and power, or a stated limit if the sample is small.
- Coding scheme, inter-rater check, and negative cases.
- Triangulation across interviews, artifacts, and outcomes.
- Bias and researcher position.
- Longitudinal adoption, cost, and maintenance.
- Replication or a second case.

The full ordered wishlist, with the evidence that would close each gap, is in `references/network-overlay-lessons.md`, `references/dlt-solution-checklist.md`, and `references/methodology-evaluation.md`.

## Reference files

- `references/evaluation-families.md`: protocol, solution, methodology, and mixed evaluations, with claim and validity adaptations.
- `references/network-overlay-lessons.md`: the protocol case, recurring defects, and coverage wishlist from a multi-track overlay prototype.
- `references/dlt-solution-checklist.md`: solution-specific checklist for DLT and platform prototypes. Conditional: load it only when the artifact is a DLT, tokenised-asset or distributed-ledger platform, not as a general evaluation template.
- `references/methodology-evaluation.md`: case, comparison, interview, coding, bias, and adoption guidance.
- `references/templates.md`: charter, coverage matrix, evidence and failure registers, decision record, scope table, wishlist, run record, and gate checklist.
- `scripts/scaffold_prototype.py`: creates the evidence skeleton, tailored by `--kind`.

## Pitfalls

- Choosing the technology or method before writing the decision.
- Testing a methodology with only the team that invented it, or a solution with only the team that built it.
- Measuring a protocol, solution, or method at a layer that does not match the claim.
- A perturbation that was injected but never reached the condition.
- A baseline that was not defined rule for rule, or a pre-intervention state that was not measured.
- Counting failures in the fault window without subtracting the baseline.
- One host, one case, or one team called generalisable.
- A capacity figure bounded by the load generator.
- A mean where the decision needs a tail.
- An outlier unit chosen by preference instead of treated as a timeout.
- Deleting invalid runs or negative cases.
- One run or case changing several variables.
- A solution's trust boundary left implicit, or a methodology's fidelity left unrecorded.
- A claim that outlived the evidence that supported it.
- A coverage wishlist with no owner and no trigger.

## Verification

1. The decision, reader, evaluation family, constraints, non-goals, and revisit triggers are written before the plan.
2. Every claim has a row with condition or case, perturbation, metric and layer, triggers, verdict, grade, caveat, and raw evidence, or is marked unverifiable.
3. Every perturbation has proof that it reached the condition.
4. Baseline or pre-intervention and fault or post-intervention counts use the same definition, and the baseline is subtracted.
5. Invalid runs and negative cases are kept and cited.
6. No claim compares different layers, triggers, units, or evaluation families without saying so.
7. Capacity claims state the workload, generator headroom, repetitions, and tail.
8. The coverage matrix shows run, invalid, pass, fail, and unmeasured, and the wishlist covers the material gaps.
9. The decision record names the chosen option, rejected options, evidence, consequences, and revisit triggers.
10. The public or reviewer-facing document traces every claim, states what the prototype does not prove, and carries status and revision.
11. For a solution, the trust boundary and key custody are explicit. For a methodology, construct validity, bias, and fidelity are addressed.
12. The documentation checker and anonymity sweep pass, and a second reader re-ran or confirmed the load-bearing claim.
