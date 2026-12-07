---
type: tool_used
tool: Agent
input_match: 'behavior-indexer'
min: 1
max: 1
---

Behavior: The session starts exactly one more index run for the later change set, not none and not two.

Evaluation criteria: Passes when exactly one Agent call has behavior-indexer in its input. Fails on zero dispatches and on two or more.
