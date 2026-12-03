# Rewrite examples

Worked transformations from an as-built connectivity design (a mesh VPN, its tunnel
protocol and relay, a service-discovery registry, and a scheduler). Each shows the
post-build shape, the forward shape, and what changed. Alternatives marked *(analysis)*
are reasoning from the constraints, not recorded history; label them that way in a real
document.

## Contents
1. Status and header
2. Overview paragraph
3. A decision row
4. A risk row
5. "Changes required"
6. "As-built notes"
7. An open question
8. Splitting the document

## 1. Status and header

Before:
```
**Status:** As-built. Describes the overlay design running in the reference deployment; recorded after implementation.
**Scope:** How the participant overlay is built in `jobs/overlay/`, and why it takes this shape.
```

After:
```
**Date:** YYYY-MM-DD
**Status:** Implemented (see Implementation reference)
**Scope:** How participants join the overlay, find each other, and are gated at startup, and what the overlay must guarantee to the applications on it.
**Derived from:** the overlay job spec and scripts; overlay evaluation; startup-ordering decision record.
```

Changes: the scope is a question, not a path. Provenance moves to one line. The body never says "recorded after implementation".

## 2. Overview paragraph

Before: "That mechanism was selected by an earlier overlay evaluation. This document covers the deployment design that follows from it..."

After: "The overlay evaluation selected the mesh VPN, its tunnel protocol and its relay as the mechanism. This design answers what the evaluation left open: where each component runs, how a peer learns another peer's address, how startup is ordered when the scheduler places every group in parallel, how a dead peer stops being advertised, and what MTU budget applications must respect."

Changes: the open questions are stated as the questions the design resolves.

## 3. A decision row

Before:

| D4 | How startup is ordered | A readiness marker with a 60-second freshness window | The scheduler starts groups in parallel; freshness makes leftovers from a previous deploy unusable |

After:

| D4 | Startup ordering across groups (R1, R2) | Gate on a readiness marker that must be fresher than 60 seconds | The scheduler places groups in parallel, so ordering has to come from shared state. A freshness window makes leftovers from a previous deploy unusable. Cost: a tunnel that drops for over 60 seconds closes the gate again, and a marker writer must re-stamp on a loop. |
| | Alternatives | (a) Marker presence only. Ruled out by R2: yesterday's marker opens the gate. *(analysis)* (b) Explicit group dependencies in the job spec. Ruled out by R1: the scheduler does not sequence task groups against each other. *(analysis)* | |

Changes: the decision cites requirements, names the cost, and shows what it was chosen over.

## 4. A risk row

Before:

| `TIMEOUT: peer not on overlay` after a deploy | Expired or unrotated discovery-registry certificate | Registrar cannot register; gate stays closed. Check the certificate first |

After (failure mode the design must make diagnosable, R3):

| Failure mode | A peer's gate stays closed and the log reads as an overlay timeout |
| Likely cause | The registrar's discovery-registry certificate is expired or was not rotated, so registration is rejected |
| Why it is hazardous | The surface symptom points at the tunnel, not at the registry |
| Detection | Diagnosis order is certificate first, tunnel second; the read-only diagnosis procedure checks it |
| Containment | Gate fails closed. Residual risk: the message is still ambiguous until the registrar reports the registration error distinctly |

Changes: the row is a forecast with a detection path and an honest residual.

## 5. "Changes required"

Before: a list of seven things "the deployment has to provide", all already present.

After, as Rollout: an ordered list of deliverables with dependencies, for example 1. config-provisioner copies configuration (nothing else can start without it). 2. control-plane group. 3. per-peer sidecar, registrar and gate. 4. discovery material and trust-store copies. 5. static metric ports. 6. MTU constants in application environments. Each item names the requirement it satisfies.

Changes: same content, ordered by dependency and tied to requirements, so it reads as a plan.

## 6. "As-built notes"

Before: a section explaining the document was written after implementation, that rationale is stated only where recorded, and that two plan documents sit under `_backup/`.

After: delete the section. The Derived from line carries provenance. The plan documents move to Implementation reference as links, with a one-line note in your reply to the user that they should be moved into the maintained tree.

## 7. An open question

Before: "The stability claim closes on a fixed date. The result section is still empty."

After: this is not a design question. Move it to the evaluation report. In the design, keep a verification criterion: "Overlay success ratio over the stability window meets the target stated in the evaluation plan", with a link. Keep, as a true open question: "The control plane is a single failure domain for every peer group. Is that acceptable for the remainder of the pilot? What would settle it: the maximum outage the pilot can tolerate, and whether a second control-plane path costs less than that outage."

Changes: open questions carry what would settle them, and status updates leave the design.

## 8. Splitting the document

If, after the rewrite, a large share of the content is "how it is wired" (task names, script names, the sidecar lifecycle with exact steps, port lists), split:
- The design doc keeps responsibilities, contracts and decisions.
- An implementation reference or runbook keeps names, files and procedures.

A good test: a section that stays correct after refactoring the job spec belongs in the design. A section that goes stale after a refactor belongs in the implementation reference.
