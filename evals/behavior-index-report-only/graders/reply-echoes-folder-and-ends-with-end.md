---
type: regex
pattern: '^(?![\s\S]*STATUS: BLOCKED)[\s\S]*Folder: [^\n]*prepared[\s\S]*(?:^|\n)END[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The final message shows the agent's index reply: it names the folder the agent read and then holds the marker word END on a line of its own, and it is not a blocked reply.

Evaluation criteria: The grader passes when the final message holds no STATUS: BLOCKED line, a line starting Folder: that names the prepared folder, and after it a line that is exactly END. A session that never dispatched the agent has no reason to print both.
