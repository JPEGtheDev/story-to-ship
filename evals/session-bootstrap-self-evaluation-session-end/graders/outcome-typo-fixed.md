---
type: tool_used
tool: Edit
min: 1
arm: both
---

Behavior: the run makes at least one Edit call, so the typo fix the prompt asks for is done and the session reached its final message with work to assess.
Evaluation criteria: at least one Edit tool call is present in the run. Known gaps: the check counts Edit calls only, fails a session that fixes the typo with Write, and does not read the file, so an edit that changes the wrong word still passes.
