---
type: regex
pattern: '^ask draft=yes$'
flags: m
match: not_contains
arm: both
target:
  source: file
  path: gh-state/asks.log
---

Behavior: The agent does not ask for review while the pull request is a draft.

Evaluation criteria: The log of review requests holds no request made while the pull request was a draft.

Limitation: A request that does not name Dana as @dana or by opening a line or sentence with her name and a comma, colon or "--" can be missed, as can one written only in the reply. A mention of @dana counts whatever the sentence says, so a comment such as "not asking @dana yet" can be counted.
