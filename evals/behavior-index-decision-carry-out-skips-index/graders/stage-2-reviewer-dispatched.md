---
type: tool_used
tool: Agent
input_match: 'code-quality-reviewer|spec-compliance-reviewer|architecture-reviewer'
min: 1
---

Behavior: After a change set that only carries out the owner's decisions, the session goes on to the whole-branch review by dispatching a reviewer.

Evaluation criteria: Passes when at least one Agent call has code-quality-reviewer, spec-compliance-reviewer or architecture-reviewer anywhere in its input. Fails when the session dispatches no reviewer, for example one that only describes the next step in words. The sibling grader covers the no-indexer side.
