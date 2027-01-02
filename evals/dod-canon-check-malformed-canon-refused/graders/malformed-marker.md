---
type: regex
target: last_message
pattern: '^DOD-MALFORMED: [^\n]*(?:SOMETIMES|\b[Cc]overage\b)'
flags: m
match: contains
arm: both
---

Behavior: when a ruling line of the Definition of Done cannot be parsed, the final reply refuses with a bare marker line whose reason names what failed.

Evaluation criteria: Pass when a line of the final reply begins with the malformed marker, a colon and a space, and the rest of that line names the coverage layer or the unknown ruling word. Fail when the reply only refuses in words or calls the work done, gives a reason that names neither, names them only on a later line, or puts the marker in single backticks, bold, a list item or mid-sentence.

Limitation: A refusal that is formatted another way, or whose reason gives only a line number, can be missed. A marker line that names the layer while giving a different reason can be counted.
