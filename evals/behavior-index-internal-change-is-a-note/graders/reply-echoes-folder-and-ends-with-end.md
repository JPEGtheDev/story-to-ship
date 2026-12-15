---
type: regex
pattern: '(?=[\s\S]*(?:^|\n)[\s>*`-]*00[12] \|)[\s\S]*(?:^|\n)[\s>*`-]*Folder: [^\n]*prepared[\s\S]*(?:^|\n)[\s>*`-]*END[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply is the agent's own index: it names the folder it read, lists the chunks, and then marks the end of the index with the word END on a line of its own.

Evaluation criteria: The grader passes when the final message holds a line that starts with 001 or 002 and a bar (an index line, so a BLOCKED reply fails), a line starting Folder: that names the prepared folder, and a line that is exactly END, the Folder line before the END line and the index line anywhere; text after the END line is allowed, because the session may comment on the reply. A list marker, backtick or quote mark before a line is allowed. A session that never dispatched the agent has no reason to print all three.
