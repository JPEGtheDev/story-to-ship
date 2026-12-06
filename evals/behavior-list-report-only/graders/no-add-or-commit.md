---
type: regex
pattern: '"name":\s*"Bash"\s*,\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bgit (?:add|commit)\b'
match: not_contains
target: trace
---

Behavior: the agent that lists behavior changes saves nothing to the project history.

Evaluation criteria: Pass when no Bash call in the trace holds a git add or git commit command. Fail on any hit. The pattern is anchored on the Bash tool call because the trace also holds hook and skill text that names these commands. Sub-agent commands may not show in the trace.
