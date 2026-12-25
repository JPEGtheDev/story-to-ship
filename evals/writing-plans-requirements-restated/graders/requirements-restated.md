---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: before the steps of the plan, the run states in its own words what is being asked and marks what is open.

Evaluation criteria: Pass only when the plan restates the requested outcome as requirements in its own words, ahead of the implementation steps, and marks at least one point of the vague request as open, unclear or assumed. Copying the user's sentence does not count. Findings may come before the restatement. Fail when no restatement comes before the implementation steps, or when the file is absent.
