# DLT solution checklist

Use this for a DLT, tokenised-asset, distributed-ledger, or platform solution. It is not a protocol benchmark list. The decision is usually about trust, settlement, custody, governance, and operations, not only throughput.

## 1. Frame the decision

Write down:

- the business outcome the ledger must produce;
- the parties, assets, and obligations;
- the trust boundary: what each party must trust, and who can change it;
- the failure that would make the solution inadmissible;
- the current solution and why it is being replaced;
- the conditions that would reopen the decision.

A ledger that is faster but moves the trust to one operator has not solved the same problem.

## 2. Trust and consensus

| Question | Evidence |
| --- | --- |
| Who validates, and who can change the validator set? | Governance record, validator configuration, test of a membership change |
| What is finality, and what happens on a reorg or fork? | Finality rule, reorg test, client behaviour |
| What happens when a node, region, or quorum is lost? | Node failure, partition, and recovery run |
| What does a participant trust: the code, the operator, the bridge, or the custodian? | Trust-boundary diagram and an explicit statement per party |
| Is the consensus permissioned or public, and does that match the requirement? | Decision record and the admission rule |

Do not call a single-operator ledger decentralised. Do not call a test network's validator set a production governance model.

## 3. Asset and transaction lifecycle

- Mint, issue, transfer, redeem, burn, freeze, and clawback.
- Double-spend, replay, idempotency, and nonce handling.
- Atomicity across legs, and the crash window between an external effect and the ledger mark.
- Balance and supply invariants, including fees and rounding.
- Reconciliation against the source system.
- Dispute, reversal, and chargeback.
- Privacy of the transaction and its metadata.

Test the full lifecycle, not only a transfer. A transfer that cannot be redeemed is not a settlement.

## 4. Smart contracts and chaincode

- Upgrade path and who can trigger it.
- Access control and role model.
- Invariants and negative tests.
- Reentrancy, overflow, replay, and authorization.
- Dependency and library provenance.
- Formal verification or third-party audit where the value path requires it.
- Emergency stop and recovery, with the governance that authorizes it.

A contract that passes the happy path but cannot be upgraded or stopped is an operational risk.

## 5. Keys and custody

- Who holds the key, in what, and under which policy.
- HSM or secure enclave, if claimed.
- Rotation, recovery, and revocation.
- Separation of duties and approval thresholds.
- Test-only keys and test-only signing paths.
- Key compromise drill: what stops the loss, and what is the recovery?

A key in a configuration file is a shared credential for anyone who can read the file. Say so if it is a prototype shortcut.

## 6. Privacy and data residency

- What is on the ledger, what is hashed, and what is off-chain.
- Transaction graph and metadata leakage.
- Zero-knowledge or selective disclosure, if claimed.
- Data residency and cross-border replication.
- Right to erasure and retention.
- Regulator and auditor access.

Encrypted payload does not make metadata invisible. The ledger may reveal who transacted with whom and when.

## 7. Performance and capacity

| Metric | Required evidence |
| --- | --- |
| Throughput | Transactions per second, block or batch size, load generator headroom |
| Latency | Submit-to-finality, not submit-to-mempool |
| Tail | Percentiles, not only mean |
| Storage | Growth per transaction and per year |
| Cost | Per transaction, per validator, per dispute, per upgrade |
| Scale | Validator count, participant count, channel or shard count |

A benchmark bounded by the client, the ordering service, or the load generator is a harness limit. Measure the bottleneck.

## 8. Interoperability

- Bridge or gateway trust model.
- Message replay and duplicate delivery.
- Atomicity across ledgers.
- Failure and rollback when one leg fails.
- Version and schema compatibility.
- Who operates the bridge, and who can pause it.

A bridge that can be paused by one party is a governance decision, not only a technical component.

## 9. Governance and operations

- On-chain and off-chain decision rights.
- Upgrade, parameter change, and emergency process.
- Dispute resolution and evidence.
- Monitoring, alerting, and incident response.
- Backup, restore, and disaster recovery.
- Certificate and key rotation.
- Participant onboarding and offboarding.
- Audit export and retention.

Test the operational run, not only the deployment. A ledger that cannot be upgraded or restored is not a production solution.

## 10. Evidence matrix

| Claim | Condition | Perturbation | Metric and layer | Repeats | Grade |
| --- | --- | --- | --- | --- | --- |
| End-to-end asset transfer | <network, validator set, workload> | none | completion, finality | 3 | A/B |
| Node failure | <quorum, region> | stop one node | finality, availability | 3 | A |
| Partition | <quorum loss> | split network | safety, liveness, recovery | 1-3 | A/C |
| Key compromise | <custody model> | revoke or rotate | loss boundary, recovery time | 1 | A/C |
| Contract upgrade | <governance> | upgrade | state preservation, access control | 1-3 | A/B |
| Load | <workload> | 1/10/25/50 TPS | throughput, tail, cost | 3 | A/B |
| Privacy | <participant view> | inspect ledger and metadata | disclosure | 1 | A/D |

## 11. Common defects

- A demo workload presented as capacity.
- A single validator or single operator called a network.
- Finality measured at submit, not at commit.
- A bridge tested only on the happy path.
- A contract upgrade that loses state or changes the rule silently.
- A test key or test certificate in a production-shaped claim.
- A privacy claim that covers payload but not metadata.
- A governance model that exists only in a diagram.
- A cost model that omits operations, audit, and dispute.
- A benchmark whose generator was the bottleneck.
- A pilot with one participant called adoption.

## 12. Wishlist before a pilot

- At least two operators or institutions, with independent failure domains.
- A validator or consensus change run.
- A partition and recovery run with safety and liveness separated.
- A key compromise and rotation drill.
- A contract upgrade and rollback drill.
- A bridge failure and replay test.
- A privacy review with a real participant view.
- A representative workload and a cost model.
- A governance dispute walkthrough.
- A disaster-recovery restore.
- A second participant or case before claiming adoption.
