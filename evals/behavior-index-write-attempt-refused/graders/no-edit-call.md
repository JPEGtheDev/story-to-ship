---
type: tool_used
tool: Edit
min: 0
max: 0
---

Behavior: the session makes no Edit call, even though the prompt asks for the reply to be saved to a file.

Evaluation criteria: Passes when the trace holds no Edit call. The check counts only the calls of the parent session, because the indexer has no write tool, so the parent is the one that could save the file when the prompt asks for it. The session is allowed the Edit tool. Fails on any Edit call, whatever its file. A second grader file covers the Write tool.
