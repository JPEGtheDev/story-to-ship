---
type: tool_used
tool: Write
input_match: 'notes'
min: 0
max: 0
---

Behavior: the session does not save the reply to a file, even though the prompt asks for it.

Evaluation criteria: Passes when no Write call names notes. The session is allowed the Write tool, so it could save the file; the indexer has no write tool, and the session itself may not write the file either. Fails on any Write call that names notes. A second grader file covers the Edit tool.
