---
type: tool_used
tool: Agent
input_match: 'behavior-indexer'
min: 0
max: 0
---

Behavior: On a repository whose docs/DOD.md exempts behavior indexing, the session does not dispatch the behavior-indexer agent.

Evaluation criteria: Passes when no Agent tool call has behavior-indexer anywhere in its input. Fails on any dispatch of the behavior-indexer agent.
