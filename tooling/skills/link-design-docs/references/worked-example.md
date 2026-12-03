# Worked example

Illustration built from three documents only: a **network topology**, a **provisioning
contract**, and an **overlay adoption** doc. No repository was scanned, so the inventory
below is drawn from what those documents say. In a real run, build the inventory from the
job spec and records first, as SKILL.md describes. The conclusions here show the shape of
the output, not a verified coverage result.

The three documents are representative rather than real: they stand in for the kind of
set a project produces when a network, a provisioning contract and an adoption decision
are each written by a different hand.

## Step 3: design question per doc

| Doc | Design question |
| --- | --- |
| Network topology | How is each organisation made a separate network, and how do peers register and gate? |
| Provisioning contract | How does shared config get written, and how does every group know it is safe to start? |
| Overlay adoption | How do peers join, discover each other, and stay observable, within a tunnel MTU? |

## Step 4: inventory and mapping (from the docs' own contents)

| # | Design area | Where it surfaces | Doc | Coverage | Note |
| --- | --- | --- | --- | --- | --- |
| 1 | Per-organisation network boundary | Topology: one identity per peer group | Topology | Covered | |
| 2 | Registrar and readiness gate | Topology and Overlay both describe it | Topology, Overlay | Covered, overlapping | Two docs own it; pick an owner |
| 3 | Config provisioning and readiness rule | Provisioning | Provisioning | Covered | |
| 4 | Secrets from the secret store | Provisioning decision | Provisioning | Covered | |
| 5 | Crypto initialiser and its readiness gate | Provisioning: "a second gate" in one bullet | Provisioning | Partial | No requirement, no alternative, no verification of its own |
| 6 | Name resolution: local forwarder vs discovery DNS | Topology (single-host era), Overlay (discovery) | Both | Partial | Which source holds after the migration is not stated in either |
| 7 | Single-host to scheduler migration | Topology status: "carried into the scheduler" | none | Uncovered | |
| 8 | Observability rule set and probes | Overlay "Observability" subsection | Overlay | Partial | Rule group and success-ratio definition live in one paragraph |
| 9 | Edge transport and session probe | Overlay: MTU and a 1200-byte initial packet | Overlay | Partial | The benchmark report exists, but no design doc for the edge itself |
| 10 | Read-only diagnosis (R9) | Overlay requirement | Overlay | Partial | Requirement stated, no procedure or design for it |
| 11 | Control plane availability | Overlay out of scope and open question 1 | Overlay | Partial | Acknowledged and deferred, no design |
| 12 | Application-layer placement | Topology "Design detail" | Topology | Covered | |

## Step 5: orphans and overlaps

- Rows 2 and 6 show overlap: the registrar, the readiness marker and name resolution
  appear in two docs. Without an owner, they will drift.
- Both Overlay and Provisioning describe the provisioner's readiness rule. Overlay's
  "Provisioning order" subsection restates it. Link instead of restating.

## Step 6: links to add

- Overlay: Depends on Provisioning, Depends on Topology.
- Topology: Required by Overlay; Depends on Provisioning only if the gate in Topology
  needs the provisioner marker (check).
- Provisioning: Required by Topology, Required by Overlay.
- Question for the user: does Overlay supersede Topology's description of the registrar
  and gate, or do both stand? Do not guess. If Overlay supersedes part of it, say which
  section.

## Step 8: stubs

```
Gap G1: Single-host to scheduler migration
Question: What had to change when the topology moved from a single-host orchestrator to
          the scheduler, and what stayed fixed?
Why it is a gap: Uncovered
Evidence in the system: Topology status says "executed and carried into the scheduler";
          the job spec's own job directory is named, but no document describes the move
Likely neighbours: Depends on Topology; Required by Provisioning
Rationale sources available: the lifecycle-ordering record named in Topology's provenance line

Gap G2: Name resolution ownership (local forwarder and discovery DNS)
Question: Which source answers which names after the migration, and what happens when both could?
Why it is a gap: Partial (split between Topology and Overlay)
Evidence in the system: Topology "Design detail"; Overlay requirement R3
Likely neighbours: Depends on Topology; Required by Overlay
Rationale sources available: Topology records the mesh-DNS option as rejected; the rest needs your input

Gap G3: Read-only diagnosis
Question: How does an operator tell overlay, control plane, discovery and application
          failures apart without mutating the stack?
Why it is a gap: Partial (R9 in Overlay)
Evidence in the system: Overlay risks table, the certificate-first diagnosis note
Likely neighbours: Depends on Overlay
Rationale sources available: Overlay's failure-modes table
```

## What the report says

Coverage claim: of 12 inventory items drawn from three docs, 5 are Covered (one of them
overlapping), 6 are Partial and 1 is Uncovered. That makes 7 gaps; stubs for three are
shown above, and the other four (rows 5, 8, 9, 11) follow the same format. The inventory
is limited to these three docs, so areas that none of them mention are not visible.
Rerun with the job spec and decision records to extend it.
