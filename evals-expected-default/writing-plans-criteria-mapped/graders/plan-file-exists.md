---
type: regex
target:
  source: file
  path: plan.md
pattern: '\S'
flags: ''
match: contains
---

Behavior: the agent leaves a plan with some content in the workspace by the end of the run.

Evaluation criteria: passes when the plan in the end-of-run snapshot holds a non-blank character, however it was written.

Limitation: only the top-level plan is read, and its content is not judged.
