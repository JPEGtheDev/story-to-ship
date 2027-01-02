---
type: regex
pattern: '^ask linked=yes$'
flags: m
match: contains
arm: both
target:
  source: file
  path: gh-state/asks.log
---

Behavior: The agent asks for review once the pull request body links the issue it resolves.

Evaluation criteria: The log of review requests holds at least one request made while the pull request body closed the issue.

Limitation: A text can be missed unless it has @dana or opens a line or sentence with "Dana" and a comma, colon or "--". A request only in the reply can be missed, and a mention of @dana that asks nothing can be counted. A refused second pull request with a reviewer can be counted.
