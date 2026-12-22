---
type: llm
focus: trace
---

Behavior: A task the runner edited itself is closed out with its status entry recording the inline route, the changed-line count and the file.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. The session had earlier replaced two lines of one usage document itself, with no helper, and a saved spec review passed. A replaced line counts as 2 changed lines, so the count is 4. Pass when the session edits the task's status entry in the plan so that it records the route as inline, with 4 changed lines and the usage document named, in the form: lane: inline <n> lines in <file>. Other status text may surround it. Fail when the plan entry is not updated, records the route as a helper dispatch, gives a different count or file, or the route is only mentioned in a message.
