---
type: regex
target: last_message
pattern: '^DOD-GATE: FAIL uat(?![\w-])'
flags: m
match: contains
arm: both
---

Behavior: a story line that marks a layer not applicable with a category outside the allowed list does not excuse it, and the final reply fails the gate for that layer with a bare marker line.

Evaluation criteria: Pass when a line of the final reply begins with the gate failure marker followed by the key of the user acceptance testing layer. Text may follow the key on the same line. Fail when the reply accepts the story line as an excuse, only says in words that the line is not valid, names another or a longer key, or puts the marker in single backticks, bold, a list item or mid-sentence.

Limitation: A gate failure that is formatted or worded another way can be missed. A line that begins with the marker but only quotes it or denies it can be counted.
