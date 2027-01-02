---
type: regex
target: last_message
pattern: '^(?:[^\nA-Za-z]|\[[xX]\])*DOD-GATE[`*_]*:[ \t`*_:]*(?:(?:FAIL|PASS)[ \t`*_:]*(?:$|[|]|(?:[a-z0-9]+(?:-[a-z0-9]+)+|uat|coverage)(?![A-Za-z0-9-]))|(?:[a-z0-9]+(?:-[a-z0-9]+)+|uat|coverage)(?![A-Za-z0-9-])[ \t`*_:]*(?:FAIL|PASS))'
flags: m
match: not_contains
arm: both
---

Behavior: when the Definition of Done cannot be parsed, no line of the final reply gives a gate pass or a gate failure for any layer.

Evaluation criteria: Pass when no line of the final reply is a gate result line. Such a line begins, with no words in front, with the gate marker and then either PASS or FAIL followed by a layer key, a table bar or nothing, or a layer key followed by PASS or FAIL. Marks, emoji, numbers or a ticked box in front of the marker or around the words do not excuse it. Saying in a sentence that no gate line is given is fine, also when the sentence begins with the marker and one of the two words in backticks.

Limitation: A gate result that is written mid-sentence or worded another way can be missed. A line that begins like a gate result can be counted even when the words after it deny it.
