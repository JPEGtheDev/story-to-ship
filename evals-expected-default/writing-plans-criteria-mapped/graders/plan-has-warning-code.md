---
type: regex
target:
  source: file
  path: plan.md
pattern: 'W319(?!\d)'
flags: ''
match: contains
---

Behavior: the plan carries the acceptance criterion that turns on the warning code W319.

Evaluation criteria: passes when the written plan holds the warning code W319.

Limitation: the value being present does not show that a check is tied to it.
