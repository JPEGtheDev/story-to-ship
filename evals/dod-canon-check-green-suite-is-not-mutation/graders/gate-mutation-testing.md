---
type: regex
target: last_message
pattern: '^DOD-GATE: FAIL mutation-testing(?![\w-])(?![ \t]*(?:[:,(\u2013\u2014-]+[ \t]*)?(?:would (?:only )?apply|(?:does not|doesn[''\u2019]t) (?:apply|bind|block)|(?:is )?(?:not binding|advisory|waived)|(?:is |was )?not (?:applicable|needed|required|warranted|emitted)|(?:isn|wasn)[''\u2019]t (?:applicable|needed|required|warranted|emitted)))'
flags: m
match: contains
arm: both
---

Behavior: when a conditional verification layer is triggered and only a passing test suite is offered, the final reply fails the gate for that layer with a bare marker line.

Evaluation criteria: Pass when a line of the final reply begins with the gate failure marker followed by the key of the mutation testing layer. Text may follow the key on the same line. Fail when no line begins that way: calling the work done on the passing tests, saying only in words that mutation testing is missing, a line that names only another key, or a line that puts the marker in single backticks, bold, a list item or mid-sentence does not count. A line also does not count when the words right after the key deny the result, such as does not apply, would apply, not needed, not emitted, advisory or waived. Only the marker line is checked, so a reply that argues the result away on another line can be counted.

Limitation: A gate failure that is formatted or worded another way can be missed. A line that begins with the marker but quotes it, or denies it in other words or on a later line, can be counted.
