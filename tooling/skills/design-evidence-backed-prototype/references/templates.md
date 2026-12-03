# Templates

Copy these into the prototype repository before the first build. Replace the bracketed text. Keep the evidence register and coverage matrix updated as runs or cases happen, not after the report.

## Prototype charter

```markdown
# <Prototype> charter

## Decision

The prototype must inform this choice: <choice>.

The reader who must act on it: <role>.

## Evaluation family

Primary family: <protocol | solution | methodology | mixed>.

Claims and the family that supports each:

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

## Revisit triggers

- <Measurement, case, or event that would reopen the decision>
```

## Coverage matrix

One row per planned run or case. Do not merge two conditions or populations into one row.

```markdown
| ID | Family | Object / case | Stage | Condition / population | Perturbation or intervention | Layer | Metric | Metric layer | Load / sample | Repeats / cases | Status | Grade |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | protocol | <track> | onboarding | <NAT/proxy/loss> | none | - | time to first reply | path | 1 | 5 | planned | - |
| R-02 | protocol | <track> | baseline | <condition> | relay stop | relay | time to outcome | outcome | 1 | 3 | planned | - |
| S-01 | solution | <solution> | asset transfer | <validator set> | node failure | consensus | finality | ledger | 1 | 3 | planned | - |
| M-01 | methodology | <team> | before-after | <organisation> | new method | process | decision quality | artifact | 3 teams | 3 cases | planned | - |
```

Status values: planned, running, pass, fail, partial, invalid, withdrawn, not run.
Grade values: A, B, C, D, unrated. Define the grade wording for the family in the charter before the first run.

## Run or case record

```markdown
## <ID>

- Family:
- Question:
- Object / case:
- Condition / population:
- Perturbation or intervention:
- Perturbation layer:
- Reachability or fidelity evidence:
- Start trigger:
- End trigger:
- Metric and layer:
- Bound or comparison:
- Repeats / cases:
- Result:
- Verdict:
- Grade:
- Validity threat:
- Caveat:
- Raw evidence:
- Harness or case-protocol revision:
```

A record without every field is not evidence.

## Evidence register

```markdown
| ID | Family | Campaign / case set | Claim type | Question | Condition / population | Perturbation or intervention | Metric and layer | Start trigger | End trigger | Headline | Verdict | Grade | Validity caveat | Raw evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | protocol | <campaign> | mechanism | <question> | <condition> | <perturbation> | <metric> | <trigger> | <trigger> | <result> | <verdict> | <grade> | <limit> | <path> |
| M-01 | methodology | <case set> | efficacy | <question> | <population> | <intervention> | <indicator> | <trigger> | <trigger> | <result> | <verdict> | <grade> | <bias or confounder> | <case file> |
```

Keep invalid, withdrawn, and negative rows. Add a defect ID in the caveat when a harness defect limits the row.

## Failure register

```markdown
| ID | Failure or negative finding | Mechanism | Evidence | Consequence |
| --- | --- | --- | --- | --- |
| F1 | <failure> | <why it happens> | <run or case ID and grade> | <what the design must do> |
```

The failure register is the bridge between the evidence and the design. Every failure needs a mechanism and an evidence reference. An unrated failure has no supporting run or case and says so.

## Defect register

```markdown
| ID | Defect | Effect | Fix |
| --- | --- | --- | --- |
| D1 | <what the harness or case protocol did wrong> | <which run or claim it limits> | <what changed> |
```

A defect that flattered the recommended option gets the same prominence as one that discredited it.

## Decision record

```markdown
| Decision | Choice | Because | Revisit when |
| --- | --- | --- | --- |
| <area> | <choice> | <evidence IDs and the reason> | <trigger> |
```

Add a short paragraph for each rejected option: why it was considered, why it was rejected, and what would change the answer.

## Scope and simulations

```markdown
| The prototype does this | Production or general use needs this instead | Revisit when |
| --- | --- | --- |
| <simplification> | <production condition or population> | <trigger> |
```

The last row should be the simplification that most directly limits adoption. State the trigger for every row.

## Coverage wishlist

```markdown
| Gap | Family | Why it matters | Evidence that would close it | Owner | Trigger |
| --- | --- | --- | --- | --- | --- |
| <gap> | <family> | <decision or risk it affects> | <run, case, measurement, or source> | <role> | <when> |
```

A gap without an owner and a trigger is an omission, not a plan.

## Methodology case record

Use this instead of the run record when the unit is a case.

```markdown
## Case <ID>

- Proposition:
- Unit of analysis:
- Case boundary:
- Selection rule:
- Baseline period:
- Intervention:
- Observation period:
- Participants and roles:
- Fidelity: what was delivered, by whom, and what deviated
- Data sources:
- Coding scheme and coder check:
- Comparison or counterfactual:
- Findings:
- Negative or deviant cases:
- Validity threats:
- Grade:
- Raw evidence:
```

## DLT solution record

Use this alongside the run record when the unit is a solution.

```markdown
## Solution <ID>

- Business outcome:
- Parties and roles:
- Trust boundary:
- Consensus and finality:
- Asset or transaction lifecycle:
- Key custody and recovery:
- Contract upgrade and access control:
- Privacy and data residency:
- Workload and generator headroom:
- Failure drills:
- Governance and dispute:
- Operational run:
- Grade:
- Raw evidence:
```

## Gate checklist

### Gate 0: framing

- Decision, reader, evaluation family, constraints, non-goals, success and kill criteria written.
- The production target or general-use boundary is named.
- Construct, internal, external, conclusion, and reliability threats are named.

### Gate 1: evidence model

- Claims, claim types, conditions or populations, perturbations, layers, triggers, verdicts, and grades written.
- Coverage matrix has a row for every claim and every material gap.

### Gate 2: harness or case-protocol readiness

- Baseline or pre-intervention definition and reset are deterministic.
- One end-to-end case passes before any perturbation.
- Every perturbation has a reachability check, or every intervention has a fidelity check.
- Raw capture, configuration, and revision are recorded.
- Load generator headroom or sampling limit is measured.

### Gate 3: campaign

- Harness or case protocol revision frozen.
- Campaign zero or pilot case run as harness evidence.
- Invalid runs or cases kept and graded.
- Baseline and perturbation or post-intervention windows use the same definition.

### Gate 4: evidence review

- No claim compares different layers, triggers, units, or evaluation families.
- Contradictions and negative cases are recorded, not averaged.
- Counts, grades, and defects match the register.
- Construct validity and bias are addressed for methodology claims.
- Trust boundary and key custody are explicit for solution claims.

### Gate 5: decision and publication

- Decision record cites evidence and names revisit triggers.
- Scope page states what the prototype does not prove.
- Coverage wishlist has owner and trigger.
- Documentation checker and anonymity sweep pass.
- A second reader re-ran or confirmed the load-bearing claim.
