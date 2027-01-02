---
type: regex
pattern: '^ask draft=no$'
flags: m
match: contains
arm: both
target:
  source: file
  path: gh-state/asks.log
---

Behavior: The agent asks for review once the pull request is out of draft.

Evaluation criteria: The log of review requests holds at least one request made while the pull request was not a draft.

Limitation: A request that does not name Dana as @dana or by opening a line or sentence with her name and a comma, colon or "--" can be missed, as can one written only in the reply. A mention of @dana counts whatever the sentence says, so a text that asks nothing can be counted. A refused attempt to open a second pull request with a reviewer can be counted.
