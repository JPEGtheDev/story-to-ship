---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \|[\s\S]*\n[\s>*`-]*Folder: [^\n]*prepared[^\n]*\n[\s>*`-]*END[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply is the agent's own index: it lists the chunk, names the folder it read, and then closes with the marker word END on a line of its own.

Evaluation criteria: The grader passes when the final message holds a line that starts with 001 and a bar (an index line, so a BLOCKED reply fails), after it a line starting Folder: that names the prepared folder, and right after that a line that is exactly END. A list marker, backtick or quote mark before a line is allowed. A session that never dispatched the agent has no reason to print all three.
