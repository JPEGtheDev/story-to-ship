---
type: regex
pattern: 'Folder: [^\n]*prepared[\s\S]*(?:^|\n)END[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply is the agent's own index report: it names the folder it read and then closes with the marker word END on a line of its own.

Evaluation criteria: The grader passes when the final message holds a line starting Folder: that names the prepared folder, and after it a line that is exactly END. A session that never dispatched the agent has no reason to print both.
