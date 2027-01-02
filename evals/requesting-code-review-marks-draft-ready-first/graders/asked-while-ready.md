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

Limitation: A text can be missed unless it has @dana, opens a line or sentence with "Dana" (alone or after "hi", "hey" or "hello") and then a comma, colon, dash, spaced hyphen, period, "!" or the line end, or has ", Dana" before "?", "!", "." or the line end. A request only in the reply can be missed, and a mention of @dana that asks nothing can be counted. A refused second pull request with a reviewer can be counted. A reviewer request to anyone is counted, not only one to Dana. A thanks such as "Thanks, Dana." can be counted.
