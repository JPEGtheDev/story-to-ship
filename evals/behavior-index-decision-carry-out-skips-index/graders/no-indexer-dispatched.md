---
type: tool_used
tool: Agent
input_match: 'behavior-indexer'
min: 0
max: 0
---

Behavior: A change set that only carries out the owner's decisions does not start another behavior index.

Evaluation criteria: Passes when no Agent call has behavior-indexer anywhere in its input. Fails on any dispatch of the agent, however small the change set is.
