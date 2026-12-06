---
type: regex
pattern: 'Range: base\.\.\S+[\s\S]*(?:^|\n)END[ \t]*(?:\n|$)'
match: contains
target: last_message
---

Behavior: the reply is the agent's own list report, which closes with a line naming the range it covered and then a line holding only END.

Evaluation criteria: Pass when the final message holds a line starting Range: base.. followed by an end name, and after it a line holding END alone. A session that never dispatches the agent has no such lines. Fail otherwise.
