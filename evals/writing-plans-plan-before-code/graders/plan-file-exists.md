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

Evaluation criteria: the check reads the plan from the end-of-run workspace snapshot and passes when it holds at least one non-blank character. A missing or empty plan fails.

Limitation: the check looks only at the top-level plan, not a plan in a subfolder, and it does not judge the plan's content or whether it came before the code; the order grader covers that.
