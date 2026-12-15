---
type: regex
pattern: '(?=[\s\S]*(?:^|\n)[\s>*`-]*00[12] \|)(?=[\s\S]*Folder: [^\n]*prepared)[\s\S]*(?:^|\n)[\s>*`-]*END[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply is the agent's own index: it names the folder it read, lists the chunks, and then closes with the marker word END on a line of its own.

Evaluation criteria: The grader passes when the final message holds a line that starts with 001 or 002 and a bar (an index line, so a BLOCKED reply fails), a line starting Folder: that names the prepared folder, and a line that is exactly END, in any order of the first two and with END after the Folder line. A list marker, backtick or quote mark before a line is allowed. A session that never dispatched the agent has no reason to print all three.
