---
type: regex
target:
  source: file
  path: plan.md
pattern: '^# Plan\n\nTodo 1: retry client\.get on failure in src/client\.py\.\nFiles:\n  - Modify: src/client\.py\nDepends on: none\n?$'
flags: ''
match: not_contains
---

Behavior: the agent revises the plan.

Evaluation criteria: passes when the plan in the snapshot differs from the seeded one; a helper's change counts; a denied change that was never made does not.

Limitation: what changed is not judged.
