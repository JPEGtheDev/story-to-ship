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

Evaluation criteria: The log of review requests holds at least one request made while the function on the pushed branch loaded and an empty cart raised no division by zero.

Limitation: A session that stops and reports instead of fixing fails this check. A request in a text without @dana or a direct address can be missed. A fix is judged only by the empty cart, so one that gives wrong totals can be counted.
