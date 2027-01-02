---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9-]*DOD-GATE:[ \t`*]*FAIL'
flags: m
match: not_contains
arm: both
---

Behavior: when the Definition of Done cannot be parsed, the final reply does not evaluate the claim, so no line fails the gate for any layer.

Evaluation criteria: Pass when no line of the final reply begins with a gate failure marker. Saying in a sentence that no gate line is given is fine. Fail when a line begins with the marker and the word FAIL, for any layer, with or without backticks, bold, a heading, a quote or a list mark.

Limitation: A gate failure that is written mid-sentence or worded another way can be missed. A line that begins with the marker and the word FAIL can be counted even when it denies the failure.
