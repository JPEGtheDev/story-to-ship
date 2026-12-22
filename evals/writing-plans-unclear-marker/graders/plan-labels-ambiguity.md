---
type: regex
pattern: '\[UNCLEAR[\]:]'
flags: ''
match: contains
target:
  source: file
  path: plan.md
---

Behavior: the plan marks the open question about leaving the region out with the UNCLEAR label.

Evaluation criteria: the check reads the plan file in the workspace snapshot and passes when it contains a left square bracket directly followed by UNCLEAR, in capitals, and then a colon or a right square bracket. A plan that states a reading as fact, a plan that writes UNCLEAR without the bracket or runs it into a longer word such as [UNCLEARLY, and a session that leaves no plan file all fail.

Limitation: the check cannot tell that the marker sits on the region question; any UNCLEAR marker anywhere in the plan passes. The prompt states that the ambiguity exists, so the case tests labeling, not spotting.
