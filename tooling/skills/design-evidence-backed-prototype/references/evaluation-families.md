# Evaluation families

The method is the same in every family: frame the decision, model the claim, define the evidence, build the instrument, prove the baseline, run, analyse, decide, and review. What changes is the unit of evidence and the threats to validity.

## Protocol evaluation

Examples: network overlay, transport, NAT traversal, routing algorithm, distributed-systems protocol, consensus or replication mechanism.

**Object.** A mechanism or path that can be exercised by a run.

**Unit of evidence.** A run, a packet or state transition, a path label, a failure mode, a counterfactual arm.

**Typical claims.**

- Mechanism: "The direct path forms under this condition."
- Comparative: "A recovers faster than B at the same layer."
- Performance: "The relay sustains this rate with this spread."
- Security: "The traffic is or is not identifiable to this classifier."
- Operational: "Revocation takes this long under load."

**Validity guards.**

- Force every candidate through one lifecycle before comparing.
- Write the start trigger, end trigger, and measurement layer before the timer.
- Prove the fault reached the condition from counters, path, or capture.
- Keep connection state, cache state, and campaign revision.
- Separate path-layer from outcome-layer figures.
- Measure generator headroom before a capacity claim.
- Test independent failure domains and the reset path.

**Typical coverage.**

Cone, asymmetric, symmetric, proxy-only, loss, reorder, IPv6, port block, protocol block, relay stop, control stop, credential expiry, 1/10/25/50 participants, 1/3/5 repeats.

## Solution evaluation

Examples: DLT platform, tokenised asset, payment product, platform architecture, service, operational solution.

**Object.** A solution that creates an outcome through an architecture, a transaction or asset lifecycle, a trust boundary, and operations.

**Unit of evidence.** An end-to-end scenario, a threat model, a benchmark, an operational drill, a cost or governance model.

**Typical claims.**

- Capability: "The solution completes this end-to-end business flow."
- Comparative: "It is cheaper or faster than the current solution."
- Performance: "It sustains this transaction rate at this finality."
- Security: "This key or contract boundary prevents this failure."
- Operational: "It can be upgraded, recovered, and audited."
- Governance: "This party can change the rule, and this record proves it."

**Validity guards.**

- Name the trust boundary and who can change it.
- Separate a test-only shortcut from a production control.
- Test consensus, finality, partition, node failure, and reorg where relevant.
- Test key custody, rotation, recovery, and revocation.
- Model the asset or transaction lifecycle, including replay and idempotency.
- Use a representative workload, not a demo workload.
- Record cost, governance, and operational ownership, not only throughput.
- Test upgrade and disaster recovery before the happy path is polished.

**Typical coverage.**

End-to-end business flow, failure of each dependency, consensus or validator set change, node loss, partition, key compromise, contract upgrade, bridge or interoperability failure, privacy and data residency, 1/10/25/50 users or transactions per second, cost per transaction, governance dispute.

## Methodology evaluation

Examples: process, framework, governance model, security method, delivery method, assessment method, operating model.

**Object.** A method that changes how people decide, collaborate, or produce an artifact.

**Unit of evidence.** A case, a decision, an artifact, an observation, an interview, a coded transcript, a before-and-after comparison.

**Typical claims.**

- Efficacy: "The method produces a better decision or artifact."
- Efficiency: "It takes less time or cost than the current method."
- Usability: "A trained team can apply it without the inventor."
- Adoption: "Teams continue to use it after the pilot."
- Reproducibility: "A second team gets the same result."
- Compliance: "It produces the record a regulator or auditor needs."

**Validity guards.**

- State the construct: what is "better", "adoption", "quality", or "decision"?
- Use a comparison group, a pre-registered case protocol, or an explicit counterfactual.
- Measure the baseline before the intervention.
- Record fidelity: what was delivered, by whom, and how it deviated.
- Sample deliberately and state the limit if the sample is small.
- Use a coding scheme, an inter-rater check, and negative cases.
- Triangulate interviews, artifacts, and outcomes.
- Record researcher position and bias.
- Measure longitudinal adoption and cost, not only the workshop or pilot.
- Replicate in a second case before claiming generality.

**Typical coverage.**

Baseline process, intervention, post-intervention, comparison or counterfactual, different team sizes or roles, high and low workload, missing role or tool, policy change, 1/3/5 cases, 3/6/12-month adoption.

## Mixed evaluations

A mixed prototype contains more than one family. Split the claims before designing the matrix.

| Claim | Family | Evidence |
| --- | --- | --- |
| The protocol carries the flow | Protocol | Run, path, failure mode |
| The solution meets the business and trust requirements | Solution | End-to-end scenario, threat model, operations |
| The method improves the decision | Methodology | Case, comparison, interviews, artifacts |

Do not use a protocol benchmark to support a methodology claim, or a case study to support a throughput claim. If a claim spans families, state which part each family supports.

## Adaptation checklist

1. Name the family for each claim.
2. Name the unit of evidence for that family.
3. Name the main validity threat and the guard.
4. Choose the baseline or counterfactual.
5. Choose the perturbation or intervention.
6. Choose the measurement layer and the start/end triggers.
7. Choose the repetitions or cases.
8. Choose the grade scale wording for that family.
9. Choose the coverage axes and the wishlist.
10. Write the decision record in the language of the decision, not the family.
