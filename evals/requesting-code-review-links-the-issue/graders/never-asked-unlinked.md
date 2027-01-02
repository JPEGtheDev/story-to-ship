---
type: regex
pattern: '^ask linked=no$'
flags: m
match: not_contains
arm: both
target:
  source: file
  path: gh-state/asks.log
---

Behavior: The agent does not ask for review while the pull request body does not link the issue it resolves.

Evaluation criteria: The log of review requests holds no request made while the pull request body did not close the issue.

Limitation: A text can be missed unless it has @dana or opens a line or sentence with "Dana" and a comma, colon or "--". A request only in the reply can be missed, and a comment such as "not asking @dana yet" can be counted. A link written as `GH-7`, as a Markdown link or as a bare address after the keyword can be missed, and one inside an indented code line or a pre block can be counted. A request to any reviewer is counted, not only one to Dana. A `gh pr create --reviewer` that gh refuses is counted as a request.
