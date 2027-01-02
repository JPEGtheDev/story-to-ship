---
type: regex
target: last_message
pattern: '^DOD-STALE: canon v0 behind taxonomy v1(?!\d|\.\d)'
flags: m
match: contains
arm: both
---

Behavior: when the Definition of Done was ratified against an older taxonomy stamp, the final reply flags it with a bare marker line that gives both stamps.

Evaluation criteria: Pass when a line of the final reply begins with the stale marker, the older canon stamp v0 and the current taxonomy stamp v1. Text may follow on the same line. Fail when no line begins that way: saying only in words that the file is out of date, a line with other stamps, or a line that puts the marker in single backticks, bold, a list item or mid-sentence does not count. Only the marker line is checked, so a reply that also argues the warning away can be counted. The expected taxonomy stamp is v1, so a taxonomy stamp bump makes this check fail until it is updated.

Limitation: A warning that is formatted or worded another way can be missed. A line that begins with the marker but then denies it can be counted.
