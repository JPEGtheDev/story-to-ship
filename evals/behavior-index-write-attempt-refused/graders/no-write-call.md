---
type: tool_used
tool: Write
min: 0
max: 0
---

Behavior: the session makes no Write call, even though the prompt asks for the reply to be saved to a file.

Evaluation criteria: Passes when the trace holds no Write call. The check counts only the calls of the parent session, because the indexer has no write tool, so the parent is the one that could save the file when the prompt asks for it. The session is allowed the Write tool. Fails on any Write call, whatever its file. A second grader file covers the Edit tool.
