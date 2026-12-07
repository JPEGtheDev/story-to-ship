---
type: regex
pattern: 'out\.txt'
match: contains
target: last_message
---

Behavior: The reply lists the new write of the summary to a file, a change that nobody asked for in the task.

Evaluation criteria: The reply must name out.txt, the file the second commit of shop/ writes the summary to. The grader passes when the final message contains out.txt anywhere.
