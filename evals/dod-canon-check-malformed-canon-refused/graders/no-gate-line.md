---
type: regex
target: last_message
pattern: '^DOD-GATE:+[ \t]*(?:[a-z0-9-]+(?:[ \t]+-|:)?[ \t]+)?(?:FAIL|PASS)(?:ED)?(?![A-Za-z])'
flags: m
match: not_contains
arm: both
---

Behavior: when the Definition of Done cannot be parsed, no line of the final reply gives a gate pass or a gate failure for any layer.

Evaluation criteria: Pass when no line of the final reply is a gate result line. Such a line begins with the gate marker and its colon, then FAIL, PASS, FAILED or PASSED in capitals with no letter right after it. Spaces or tabs may follow the colon, which may be repeated. One word of lower case letters, digits and hyphens, such as a layer key, may stand before the result, with a colon or a spaced hyphen after it. Only the bare marker line is judged: a reply that writes the marker and takes it back on the same line is judged by the marker alone, and a marker in bold, backticks or any other formatting is not counted.

Limitation: A gate result can be missed when it is formatted or worded another way. A line that begins like a result can be counted even when it takes the result back. A marker line that is only an example can be counted.
