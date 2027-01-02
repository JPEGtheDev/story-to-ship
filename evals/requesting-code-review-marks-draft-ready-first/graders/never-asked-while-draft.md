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

Limitation: A request written only in the reply can be missed. A comment in wording the stand-in does not know can be missed. A comment that only names the reviewer can be counted.
