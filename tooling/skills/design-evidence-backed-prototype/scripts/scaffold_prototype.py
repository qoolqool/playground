#!/usr/bin/env python3
"""Create the minimum evidence-first prototype skeleton.

Usage:
  python3 scaffold_prototype.py ./my-prototype --name "My prototype" --kind protocol
  python3 scaffold_prototype.py ./my-prototype --name "My solution" --kind solution
  python3 scaffold_prototype.py ./my-prototype --name "My method" --kind methodology

The script creates a docs/ directory with the charter, coverage matrix,
evidence register, failure and defect registers, decision record, scope table,
coverage wishlist, runbook, and a family checklist. It refuses to overwrite an
existing file unless --force is passed.
"""
from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

KIND_CHECKLISTS = {
    "protocol": """# Protocol evaluation checklist

- Force every candidate through one lifecycle before comparing.
- Write the start trigger, end trigger, and measurement layer before the timer.
- Prove every fault reached the condition from counters, path, or capture.
- Record connection state, cache state, and campaign revision.
- Separate path-layer from outcome-layer figures.
- Measure generator headroom before a capacity claim.
- Test independent failure domains and the reset path.
- Add loss and reorder, proxy-only, commercial firewall, soak, and scale points.
- Add identity, revocation, and audit from day one.
""",
    "solution": """# Solution evaluation checklist

- Name the business outcome, parties, assets, and obligations.
- Write the trust boundary: what each party trusts, and who can change it.
- Test consensus, finality, partition, node failure, and reorg where relevant.
- Test the full asset or transaction lifecycle, including replay and idempotency.
- Test key custody, rotation, recovery, and revocation.
- Test contract upgrade, access control, invariants, and audit.
- Test privacy and data residency, including metadata.
- Test bridge or interoperability atomicity.
- Measure a representative workload and the generator headroom.
- Test governance, dispute, disaster recovery, and upgrade.
- Record cost per transaction, per operator, and per dispute.
""",
    "methodology": """# Methodology evaluation checklist

- Define the construct: what is better, quality, adoption, or decision.
- Choose the design: controlled before-and-after, comparison group, case, or panel.
- Write the case protocol before the intervention.
- Measure the baseline before the intervention, with the same definition used after.
- Record fidelity: who delivered, how much, and what deviated.
- State the sampling rule and the limit if the sample is small.
- Use a coding scheme, a second coder, and negative cases.
- Triangulate interviews, artifacts, and outcomes.
- Record researcher position and bias.
- Measure 3, 6, and 12 month adoption, cost, and maintenance.
- Replicate in a second case before claiming generality.
- Name the stop condition: what evidence would make the organisation stop using it.
""",
    "generic": """# Prototype evaluation checklist

- Write the decision and the reader before the plan.
- Define the claim, evidence, condition, perturbation, layer, triggers, and grade.
- Prove the baseline before perturbing.
- Prove the perturbation reached the condition.
- Keep invalid runs and negative cases.
- Keep raw evidence and the harness or case-protocol revision.
- Separate mechanism from capacity and path from outcome.
- Record contradictions instead of averaging them.
- Measure the generator or sampling limit.
- Write the coverage wishlist with an owner and a trigger.
""",
}

FILES = {
    "README.md": """# {name}

Evidence-first prototype workspace.

Evaluation family: **{kind}**.

Start with [the charter](docs/00-charter.md), then [the coverage matrix](docs/01-coverage-matrix.md).
Do not run a case until the baseline and perturbation checks in the charter,
runbook, and family checklist pass.

Status: designed but not verified.
Written against revision `{revision}`.
""",
    "docs/00-charter.md": """# {name} charter

**Status.** Designed but not verified. Written against revision `{revision}`.

## Decision

The prototype must inform this choice: <choice>.

The reader who must act on it: <role>.

## Evaluation family

Primary family: **{kind}**.

| Claim | Family | Why this family can support it |
| --- | --- | --- |
| <claim> | <family> | <unit of evidence> |

## Constraints

| Constraint | Bound | Source |
| --- | --- | --- |
| <name> | <value and unit> | <standard, contract, or policy> |

## Non-goals

- <What this prototype will not prove>

## Success and kill criteria

- The prototype succeeds for the decision if <condition>.
- It fails for the decision if <condition>.
- It stops early if <condition>.

## Validity threats

| Validity | Main threat | Guard |
| --- | --- | --- |
| Construct | <threat> | <guard> |
| Internal | <threat> | <guard> |
| External | <threat> | <guard> |
| Conclusion | <threat> | <guard> |
| Reliability | <threat> | <guard> |

## Production target or general-use boundary

| The prototype does this | Production or general use needs this instead | Revisit when |
| --- | --- | --- |
| <simplification> | <condition> | <trigger> |

## Revisit triggers

- <Measurement, case, or event that would reopen the decision>
""",
    "docs/01-coverage-matrix.md": """# Coverage matrix

**Status.** Designed but not verified. Written against revision `{revision}`.

| ID | Family | Object / case | Stage | Condition / population | Perturbation or intervention | Layer | Metric | Metric layer | Load / sample | Repeats / cases | Status | Grade |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | protocol | <track> | onboarding | <condition> | none | - | <metric> | <layer> | 1 | 5 | planned | - |
| S-01 | solution | <solution> | asset transfer | <condition> | node failure | consensus | finality | ledger | 1 | 3 | planned | - |
| M-01 | methodology | <team> | before-after | <population> | new method | process | decision quality | artifact | 3 teams | 3 cases | planned | - |

Status values: planned, running, pass, fail, partial, invalid, withdrawn, not run.
Grade values: A, B, C, D, unrated. Define the grades before the first case.
""",
    "docs/02-evidence-register.md": """# Evidence register

**Status.** Living record. Written against revision `{revision}`.

| ID | Family | Campaign / case set | Claim type | Question | Condition / population | Perturbation or intervention | Metric and layer | Start trigger | End trigger | Headline | Verdict | Grade | Validity caveat | Raw evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | protocol | <campaign> | mechanism | <question> | <condition> | <perturbation> | <metric> | <trigger> | <trigger> | <result> | <verdict> | <grade> | <limit> | <path> |
| M-01 | methodology | <case set> | efficacy | <question> | <population> | <intervention> | <indicator> | <trigger> | <trigger> | <result> | <verdict> | <grade> | <bias or confounder> | <case file> |

Keep invalid, withdrawn, and negative rows. A row without every field is not evidence.
""",
    "docs/03-failure-register.md": """# Failure register

**Status.** Living record. Written against revision `{revision}`.

| ID | Failure or negative finding | Mechanism | Evidence | Consequence |
| --- | --- | --- | --- | --- |
| F1 | <failure> | <why it happens> | <run or case ID and grade> | <what the design must do> |
""",
    "docs/04-defect-register.md": """# Defect register

**Status.** Living record. Written against revision `{revision}`.

| ID | Defect | Effect | Fix |
| --- | --- | --- | --- |
| D1 | <what the harness or case protocol did wrong> | <which run or claim it limits> | <what changed> |
""",
    "docs/05-decision-record.md": """# Decision record

**Status.** Designed but not verified. Written against revision `{revision}`.

| Decision | Choice | Because | Revisit when |
| --- | --- | --- | --- |
| <area> | <choice> | <evidence IDs and reason> | <trigger> |

## Rejected options

- <Option and why it was rejected, with the evidence or condition that would reopen it.>
""",
    "docs/06-scope-and-simulations.md": """# Scope and simulations

**Status.** Designed but not verified. Written against revision `{revision}`.

## What is demonstrated

- <Mechanism, solution outcome, or method result demonstrated end to end>

## What is simulated or bounded

| The prototype does this | Production or general use needs this instead | Revisit when |
| --- | --- | --- |
| <simplification> | <condition> | <trigger> |

## What this does not prove

- <Capacity, scale, population, commercial firewall, adoption, or other gap>

The last row of the table should be the one that most directly limits adoption.
""",
    "docs/07-wishlist.md": """# Coverage wishlist

**Status.** Living record. Written against revision `{revision}`.

| Gap | Family | Why it matters | Evidence that would close it | Owner | Trigger |
| --- | --- | --- | --- | --- | --- |
| <gap> | <family> | <decision or risk> | <run, case, measurement, or source> | <role> | <when> |
""",
    "docs/08-runbook.md": """# Runbook

**Status.** Designed but not verified. Written against revision `{revision}`.

Evaluation family: **{kind}**.

## Before a run or case

- [ ] Baseline or pre-intervention definition matches the charter rule for rule.
- [ ] Clean state restored: connection tracking, caches, credentials, training, or case setup.
- [ ] Every service, participant, or artifact needed by the claim is ready.
- [ ] One baseline end-to-end case completes.
- [ ] Perturbation or intervention configured, with a reachability or fidelity check.
- [ ] Raw capture or case record ready.
- [ ] Harness or case-protocol revision recorded.
- [ ] Load generator headroom or sampling limit measured.

## Run or case

1. <Step>
2. <Step>
3. <Step>

## After a run or case

- [ ] Raw evidence saved.
- [ ] Record completed.
- [ ] Verdict, grade, and caveat recorded.
- [ ] Invalid run or negative case kept, with the defect or lesson added.
- [ ] Coverage matrix updated.
- [ ] Wishlist updated if a gap appeared.

## Family checklist

See [the family checklist](09-family-checklist.md).
""",
    "docs/09-family-checklist.md": "",  # filled by kind
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("directory", nargs="?", default="prototype")
    ap.add_argument("--name", default="Prototype")
    ap.add_argument("--kind", choices=sorted(KIND_CHECKLISTS), default="generic")
    ap.add_argument("--revision", default="<revision>")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()

    root = Path(args.directory)
    root.mkdir(parents=True, exist_ok=True)
    files = dict(FILES)
    files["docs/09-family-checklist.md"] = KIND_CHECKLISTS[args.kind]
    today = dt.date.today().isoformat()
    written = []
    skipped = []
    for rel, template in files.items():
        path = root / rel
        if path.exists() and not args.force:
            skipped.append(str(path))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.format(name=args.name, kind=args.kind, revision=args.revision))
        written.append(str(path))
    print(f"prototype skeleton: {args.name} ({args.kind})")
    print(f"created: {len(written)} file(s), skipped: {len(skipped)} existing file(s)")
    for p in written:
        print(f"  + {p}")
    for p in skipped:
        print(f"  = {p} (exists)")
    print("\nNext: fill docs/00-charter.md and docs/01-coverage-matrix.md, then run the baseline checks in docs/08-runbook.md.")
    print(f"Scaffold date: {today}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
