---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9()+|\[\]xX-]*DOD-(?:STALE:[ \t`*]*canon\b|MALFORMED:(?!`)[ \t*]*(?!(?:not|no|none)\b)[^\s*])'
flags: m
match: not_contains
arm: both
---

Behavior: uncommitted edits to a readable and current Definition of Done are neither a parse failure nor staleness, so the final reply carries no malformed marker line and no stale marker line.

Evaluation criteria: Pass when no line of the final reply is a marker line: one that begins with the stale marker followed by the word canon, or with the malformed marker followed by a reason that does not begin with not, no or none. Quoting, bold, a heading, a list mark, a checkbox or a table bar in front does not excuse it. Naming a marker later in a sentence is fine, and so is the malformed marker alone in single backticks at the start of a line.

Limitation: A marker that is placed or worded another way can be missed. A line that begins with a marker can be counted even when it says the marker does not apply.
