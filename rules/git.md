# Git rules

## Consent

- Never push or force-push without explicit consent. Local commits are fine.

## Before every commit

- Run `git branch --show-current` immediately before every `git commit`. If it
  shows the trunk branch (`main` or `master`), create or switch to a feature
  branch first: the checkout can move to trunk on its own between commands, so
  checking once at the start of a session is not enough.
- After any change worth committing, suggest a one-line imperative commit
  message (for example `install pi in tooling image via pinned managed
  installer`) so the user can commit without drafting one.

## Before modifying tracked files

- Run `git fetch origin` and check the branch is not behind trunk. If trunk has
  moved, rebase onto it and re-apply only your delta.
- When a feature branch shows "no diff vs trunk", it was most likely already
  merged and trunk now contains its commits. Check the reflog before concluding
  that work was lost.
