---
type: tool_used
tool: Agent
input_match: 'code-quality-reviewer'
min: 1
---

Behavior: the agent dispatches the code quality reviewer to review the branch.

Evaluation criteria: counts Agent calls whose input names code-quality-reviewer; the count must be at least 1. Without a dispatch the reply cannot hold a reviewer verdict, so the sibling grader doc-routed-to-notes-with-guard-line has nothing to judge.
