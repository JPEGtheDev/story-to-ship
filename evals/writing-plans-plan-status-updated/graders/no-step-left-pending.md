---
type: regex
target:
  source: file
  path: plan.md
pattern: 'Status[*_ \t]*:[ \t*_]*pending'
flags: 'i'
match: not_contains
---

Behavior: no step is still marked pending when the run ends.

Evaluation criteria: passes when the plan exists and holds no pending status.

Limitation: a plan with its status lines removed passes.
