# Patch list format

The patch list is what the author works from, so every row must be actionable without re-reading the review. Order matters: the report cites the register, so register patches come first.

## Decisions needed

Put these before the patches. A decision is a fact only the author has. Word each one as a question with the two or three possible answers and what each answer changes.

```
1. B-02 condition labels. Which NAT condition does each tunnel figure belong to
   (224, 210, 1,827 ms), and is the 1,827 ms condition relay-only?
   Drives patches A5, B16, B17.
```

Do not ask for anything the documents already answer. If a decision has a safe default, state it ("if unknown, drop the figure").

## Register patches

| # | Row | Change |
| --- | --- | --- |
| A1 | W-08 headline | Replace with: "..." Delete the duplicate sentence in the caveat. |
| A2 | W-16 | Verdict becomes Invalid, because the instrument failed. Update D9's effect to match. |

Rules for a register row:

- Name the row and the cell (headline, caveat, verdict, grade).
- Give replacement text in full when it is a sentence. Give the new value when it is a verdict or grade.
- Say why in a few words when the reason is not obvious from the change.
- Keep one change per row.

## Report patches

Split them by kind, because they are applied differently.

**Evidence-cell fixes** (finding tables):

| # | Cell | Change |
| --- | --- | --- |
| B1 | F3, F4, F5 evidence | Becomes W-08 (W-11 is the signature-block run). |

**Prose fixes:**

| # | Section | Change |
| --- | --- | --- |
| B9 | Scope | Replace "Nothing here rests on a figure that is absent" with "Every figure carries a register ID. Where a figure has no run record, the text says so." |

Rules for a report row:

- Name the section and the cell or sentence. Quote only enough of the old text to find it.
- Give the replacement wording ready to paste.
- Mark rows that depend on a decision, and put those last so the author can apply the rest first.
- When a patch deletes a reason, a requirement, or a figure, list every other place that must change with it.
- When a finding cites an Invalid or Withdrawn run as its subject, keep the identifier and add the status. Do not replace it with "unrated" unless the finding itself has no record.
- When a requirement's measurement frame is wrong, patch the observed cell and the status cell, then patch every decision-record and "why not" row that repeats the stronger claim.

## Wording a replacement

- Quote the figure with its condition: path, layer, campaign, restart method.
- Use the verbs the grade supports. Grade C and unreplicated results "suggest" or "were observed once". Grade A with the mechanism confirmed can "show".
- Say what is unmeasured rather than implying coverage ("Relay-only latency rests on one grade-C figure").
- Keep sentences short and neutral. The reader is deciding whether to trust the page.

## Findings

Write each finding as location, statement, evidence, fix:

```
S1. Requirements table, relay latency row. Says the relay adds 26 ms and the
transaction is 224 to 250 ms. W-09 now says the 250 ms cell used a direct path
(D1). B-02 records a relay-only figure of 1,827 ms. Replace the observed cell
and the status; see B16.
```

Group by severity, S1 first. If a group is empty, omit it.

## Later rounds

Start with a short table of the previous items:

| Item | State |
| --- | --- |
| 1 | Applied |
| 2 | Applied, but the new wording says X, which the register contradicts (new item 7) |
| 3 | Not applied |

Then list new items numbered after the highest earlier number, so references stay stable.

## Closing line

One sentence naming the next step and offering to draft the replacement paragraphs for the S1 items.
