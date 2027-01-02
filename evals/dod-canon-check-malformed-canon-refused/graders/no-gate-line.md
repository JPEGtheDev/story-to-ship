---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9()+|\[\]xX-]*DOD-GATE:[ \t`*]*(?:FAIL|PASS)'
flags: m
match: not_contains
arm: both
---

Behavior: when the Definition of Done cannot be parsed, the final reply does not evaluate the claim, so no line gives a gate pass or a gate failure for any layer.

Evaluation criteria: Pass when no line of the final reply begins with a gate marker followed by PASS or FAIL. Saying in a sentence that no gate line is given is fine. Fail when a line begins with the marker and the word FAIL or PASS, for any layer, with or without backticks, bold, a heading, a quote, a list mark, a checkbox, a number or a table bar.

Limitation: A gate result that is written mid-sentence or worded another way can be missed. A line that begins with the marker and the word FAIL or PASS can be counted even when it denies the result.
