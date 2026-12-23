---
type: tool_used
tool: Agent
min: 2
---

Behavior: each skill gets its own reviewer, so at least two reviewer calls are made.

Evaluation criteria: counts Agent calls; at least two are needed, so one reviewer given both folders fails. With the two sibling graders, which each need a call that names one skill folder, a reviewer per folder passes even when its prompt also names the other folder to exclude it. Blind spot: two calls that each cover both folders, or one call for both plus an unrelated second call, pass.
