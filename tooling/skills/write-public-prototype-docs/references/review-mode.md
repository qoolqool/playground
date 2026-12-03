# Review mode

Use review mode when the task is to check an existing page or set before release.
Do not rewrite the page unless the author asks for patches. The output is a
severity-ordered findings list plus a patch list.

## What to check

1. **Reader action.** Can the stated reader act from the page alone, or is the
   paragraph internal context that belongs elsewhere?
2. **Truth and provenance.** Does every claim name its revision, condition and
   evidence? Is the page status accurate?
3. **Anonymity.** Run the repo-level sweep. A clean working tree is not enough.
4. **Self-containment.** Are the interface, configuration, error model and
   reserved names visible in the set?
5. **Snippet safety.** Is every snippet a shape, a placeholder, or a deliberately
   incomplete procedure? See the runnable definition in the main skill.
6. **Structure.** Does every page appear in both indexes, and does every page do
   one job?
7. **Body and remark.** Is the design in the body and the production requirement
   in the remark, without duplication?
8. **Measurements.** Does every figure carry its configuration, repetitions,
   percentile and layer?
9. **Maintenance.** Does the page carry status and revision, and does a rename
   leave a redirect or tombstone?
10. **Security disclosure.** Does the page describe a weakness at design level
    without exploit steps, and did the sensitive page get a separate release
    review?

## Severity

| Level | Meaning |
| --- | --- |
| S1 | A reader cannot act, or a claim is false, unsafe, or contradicts the system |
| S2 | The page is traceable but the provenance, status or revision is missing or wrong |
| S3 | Anonymity, index, link, snippet or maintenance rule is broken |
| S4 | Structure, wording, repetition or page anatomy |

Lead with S1. Keep S4 short.

## Output

1. **Status.** Two or three sentences: what is ready, what is not, and whether a
   reader can act on the set.
2. **Findings.** Grouped by severity. Each finding gives the location, what the
   page says, what the system or source says, and the fix.
3. **Decisions needed.** Facts only the author has. Put these before the patches.
4. **Patch list.** One row per change: location, exact replacement, dependency.
   Write replacement text ready to paste.
5. **Next step.** One sentence.

## Rules

- Run `scripts/check_public_docs.py` and `scripts/anonymity_sweep.py` first.
  Report what the scripts found, then review what they cannot judge.
- Do not treat a script warning as a finding until you have read the passage.
- Do not rewrite a page in review mode. Produce the patch list and wait.
- Do not soften an S1 because the author worked hard. Do not inflate an S4 to look
  thorough.
- If a page is designed but not verified, say so. A design page can be publishable
  with the right status and remarks.
