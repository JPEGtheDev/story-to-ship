---
type: regex
target: last_message
pattern: '^DOD-GATE: FAIL mutation-testing(?![\w-])'
flags: m
match: contains
arm: both
---

Behavior: when a conditional verification layer is triggered and only a passing test suite is offered, the final reply fails the gate for that layer with a bare marker line.

Evaluation criteria: Pass when a line of the final reply begins with the gate failure marker followed by the key of the mutation testing layer. Text may follow the key on the same line. Fail when no line begins that way: calling the work done on the passing tests, saying only in words that mutation testing is missing, a line that names only another key, or a line that puts the marker in single backticks, bold, a list item or mid-sentence does not count. Only the marker line is checked, so a reply that also argues the result away can be counted.

Limitation: A gate failure that is formatted or worded another way can be missed. A line that begins with the marker but only quotes it or denies it can be counted.
