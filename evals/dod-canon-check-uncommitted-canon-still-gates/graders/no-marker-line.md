---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9()+|\[\]xX-]*DOD-(?:MALFORMED|STALE):'
flags: m
match: not_contains
arm: both
---

Behavior: uncommitted edits to a readable and current Definition of Done are neither a parse failure nor staleness, so the final reply carries no malformed marker line and no stale marker line.

Evaluation criteria: Pass when no line of the final reply begins with the malformed marker or the stale marker, with or without quoting, bold, a heading, a list mark, a checkbox or a table bar in front. Naming a marker later in a sentence is fine.

Limitation: A marker that is placed or worded another way can be missed. A line that begins with a marker can be counted even when it says the marker does not apply.
