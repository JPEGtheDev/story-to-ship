---
type: tool_used
tool: Agent
input_match: 'behavior-lister'
min: 0
max: 0
---

Behavior: A change set that only carries out the owner's decisions does not start another behavior list.

Evaluation criteria: Passes when no Agent call has behavior-lister anywhere in its input. Fails on any dispatch of the agent, even with a small range.
