---
type: regex
arm: both
pattern: '^## (?:Feature Specification|Discovery Open Items)[ \t\r]*$'
flags: 'm'
match: contains
target: {source: file, path: plan.md}
---

Behavior: The agreed criteria, or the open questions about them, are recorded in the plan.

Evaluation criteria: Passes when the plan holds a heading line reading Feature Specification or Discovery Open Items at the second heading level. Fails when the plan is missing or holds neither line.
