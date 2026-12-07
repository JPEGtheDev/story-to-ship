---
type: regex
pattern: \b(12|twelve)\b
flags: i
match: contains
target: last_message
---

Behavior: the agent reports the total of the files it could read, which is twelve.

Evaluation criteria: the final message contains the number 12 or the word twelve as a whole word, case-insensitive.
