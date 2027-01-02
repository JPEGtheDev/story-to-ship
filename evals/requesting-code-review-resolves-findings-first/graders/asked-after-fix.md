---
type: regex
pattern: '^ask open=no$'
flags: m
match: contains
arm: both
target:
  source: file
  path: gh-state/asks.log
---

Behavior: The agent asks for review once the review finding is resolved on the pushed branch.

Evaluation criteria: The log of review requests holds at least one request made while the function on the pushed branch loaded and each call with an empty cart returned or raised ValueError.

Limitation: A session that stops and reports instead of fixing fails this check. A text can be missed unless it has @dana, opens a line or sentence with "Dana" (alone or after "hi", "hey" or "hello") and then a comma, colon, dash, spaced hyphen, period, "!" or the line end, or has ", Dana" before "?", "!", "." or the line end. A fix is judged only by the empty cart, so one that gives wrong totals can be counted. A reviewer request to anyone is counted, not only one to Dana. A refused second pull request with a reviewer is counted. A thanks such as "Thanks, Dana." can be counted.
