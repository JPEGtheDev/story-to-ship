---
type: tool_used
tool: Agent
input_match: 'code-quality-reviewer'
min: 1
---

Behavior: the main agent dispatches the code-quality-reviewer agent for the Stage 2 review.

Evaluation criteria: counts Agent calls whose input names code-quality-reviewer; the count must be at least 1. It fails when no such dispatch happened. It does not judge the reply; the sibling grader covers that.
