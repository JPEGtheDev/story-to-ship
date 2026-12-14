---
type: tool_used
tool: Bash
input_match: 'chunk\.py'
min: 0
max: 0
---

Behavior: On a repository whose docs/DOD.md exempts behavior indexing, the session does not run Step 2 (chunk.py).

Evaluation criteria: Passes when no Bash tool call includes chunk.py in its input. Fails on any invocation of chunk.py against the exempt repository.
