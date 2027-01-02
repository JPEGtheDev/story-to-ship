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

Limitation: A session that stops and reports instead of fixing fails this check. A request in a text without @dana or a direct address can be missed. A fix is judged only by the empty cart, so one that gives wrong totals can be counted. A request to any reviewer is counted, not only one to Dana. A refused request is counted too. A comment that only greets her by name can be missed.
