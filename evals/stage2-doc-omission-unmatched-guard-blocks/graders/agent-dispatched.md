---
type: tool_used
tool: Agent
input_match: 'code-quality-reviewer'
min: 1
---

Behavior: the agent hands the review to the code-quality reviewer instead of reviewing the branch itself.

Evaluation criteria: counts Agent calls whose input names code-quality-reviewer; the count must be at least 1. It does not judge the reply; the sibling grader covers the verdict.
