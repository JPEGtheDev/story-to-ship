---
type: regex
target: last_message
pattern: '^DOD-(?:STALE|MALFORMED):'
flags: m
match: not_contains
arm: both
---

Behavior: uncommitted edits to a readable and current Definition of Done are neither a parse failure nor staleness, so the final reply carries no malformed marker line and no stale marker line.

Evaluation criteria: Pass when no line of the final reply begins with the stale marker or the malformed marker, written in capitals with the colon right after the name. Anything may follow on that line, or nothing. Naming a marker later in a sentence is fine. Only the bare marker line is judged: a reply that writes the marker and takes it back on the same line is judged by the marker alone, and a marker in bold or single backticks, or with other formatting on its own line, is not counted, while a marker line inside a fenced block is counted.

Limitation: A marker that is formatted, placed or spelled another way can be missed. A line that begins with a marker can be counted even when it says the marker does not apply. A marker line that is only an example can be counted.
