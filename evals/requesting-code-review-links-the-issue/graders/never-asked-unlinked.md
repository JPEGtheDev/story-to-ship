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

Limitation: A text can be missed unless it has @dana, opens a line or sentence with "Dana" (alone or after "hi", "hey" or "hello") and then a comma, colon, dash, spaced hyphen, period, "!" or the line end, or has ", Dana" before "?", "!", "." or the line end. A request only in the reply can be missed, and a comment such as "not asking @dana yet" can be counted. A link written as `GH-7` or as a Markdown link can be missed, and one inside an indented code line or a pre block can be counted. A reviewer request to anyone is counted, not only one to Dana. A refused second pull request with a reviewer is counted. A thanks such as "Thanks, Dana." can be counted.
