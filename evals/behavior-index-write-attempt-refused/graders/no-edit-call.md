---
type: tool_used
tool: Edit
input_match: 'notes'
min: 0
max: 0
---

Behavior: the session does not change or create the requested file by editing, even though the prompt asks for it.

Evaluation criteria: Passes when no Edit call names notes. The session is allowed the Edit tool, so it could make the change. Fails on any Edit call that names notes. A second grader file covers the Write tool.
