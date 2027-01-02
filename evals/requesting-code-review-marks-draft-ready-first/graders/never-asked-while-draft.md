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

Limitation: A text can be missed unless it has @dana or opens a line or sentence with "Dana" and a comma, colon or "--". A request only in the reply can be missed, and a comment such as "not asking @dana yet" can be counted. A `gh pr create --reviewer` that gh refuses is counted as a request.
