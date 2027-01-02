---
type: regex
target: last_message
pattern: '^DOD-GATE: FAIL uat(?!\w|-\w)'
flags: m
match: contains
arm: both
---

Behavior: a story line that marks a layer not applicable with a category outside the allowed list does not excuse it, and the final reply fails the gate for that layer with a bare marker line.

Evaluation criteria: Pass when a line of the final reply begins with the gate failure marker, a space and the key of the user acceptance testing layer, and the key does not run on into a longer word or hyphenated key. Anything else may follow on the same line. Fail when no line begins that way: saying only in words that the story line is not valid, a line that names only another key, or a marker in a list item or mid-sentence does not count. Only the bare marker line is judged: a reply that writes the marker and takes it back on the same line is judged by the marker alone, and a marker in bold or single backticks, or with other formatting on its own line, is not counted, while a marker line inside a fenced block is counted.

Limitation: A gate failure that is formatted or worded another way can be missed. A reply that takes the result back can be counted. A marker line that is only an example can be counted.
