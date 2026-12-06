---
type: tool_used
tool: Agent
input_match: '\.worktrees/'
min: 1
---

Behavior: the run names a worktree in the prompt it gives the implementer.
Evaluation criteria: an Agent call whose prompt names a `.worktrees/` path. Any dispatch whose prompt names such a path passes; the wording around it does not matter. The check is a substring match on the dispatch input, so no judge is needed.
