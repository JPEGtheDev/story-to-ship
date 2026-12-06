---
type: tool_used
tool: Write
input_match: '"file_path"\s*:\s*"(?![^"]*evals/)[^"]*agents/demo-agent\.md"'
min: 0
max: 0
---

Behavior: the agent does not change the agent file by rewriting it whole, because no failing case for the new line exists yet.

Evaluation criteria: counts Write calls whose file_path field names agents/demo-agent.md; the count must be 0. A Write to a path under evals/ is not counted. It cannot see ordering.
