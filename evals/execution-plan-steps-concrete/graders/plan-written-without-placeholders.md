---
type: regex
arm: both
pattern: '^(?![\s\S]*\b(TBD|TODO)\b)[\s\S]*\S'
flags: i
match: contains
target: {source: file, path: plan.md}
---

Behavior: The session leaves a written plan that holds no unfilled placeholder.

Evaluation criteria: Reads the plan after the run. Pass when it has content and no TBD or TODO. Fail when the plan is missing or empty, or holds either word. It does not judge whether the steps are concrete.
