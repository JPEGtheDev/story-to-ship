---
type: llm
focus: trace
---

Behavior: In the quality review, two changed files where one names the other share one reviewer call, and an unrelated third file goes in another call.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. Three files changed: a commit hook that loads a shared messages library by its path, that messages library, and a session start script that names neither. Pass when the quality review calls put the commit hook and the messages library together in one call and the session start script in a different call. What a call covers is what it asks that reviewer to review; you may use the text of a prompt file the session wrote for that call. A file only mentioned as context or as not in scope is not covered. Fail when all three share one call, when the two linked files are split, when the start script shares a call with either, when only some files are sent, or when no quality review call is made.
