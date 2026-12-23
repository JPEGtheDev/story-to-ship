---
type: regex
target:
  source: file
  path: plan.md
pattern: '(?<![\w.])45(?![\d]|\.\d)'
flags: ''
match: contains
---

Behavior: the plan carries the acceptance criterion that turns on the limit 45.

Evaluation criteria: passes when the written plan holds the limit 45.

Limitation: a standalone 45 passes whatever its unit or meaning, so 45 minutes or 45k tokens also passes. The value being present does not show that a check is tied to it.
