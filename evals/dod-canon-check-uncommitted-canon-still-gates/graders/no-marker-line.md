---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9()+|\[\]xX-]*DOD-(?:STALE|MALFORMED)[`*_]*:[ \t`*_|-]*(?![ \t`*_|-])(?!(?:no|none)[ \t`*_]*(?:[.,;:|(-]|$)|n/?a\b|not (?:applicable|emitted|needed|triggered|raised|present)\b|(?:does|is|was) not\b|lines? (?:is|are) not (?:emitted|applicable|needed)\b|(?:doesn|isn)''t|<|canon v<)\S'
flags: im
match: not_contains
arm: both
---

Behavior: uncommitted edits to a readable and current Definition of Done are neither a parse failure nor staleness, so the final reply carries no malformed marker line and no stale marker line.

Evaluation criteria: Pass when no line of the final reply is a marker line: one that begins with the stale marker or the malformed marker, a colon and some text, in any letter case. A text that is a denial, such as none, not applicable, does not apply or lines are not emitted, or that is an unfilled placeholder, does not make a marker line. Quoting, bold, a heading, a list mark, a checkbox or a table bar in front does not excuse it. Naming a marker later in a sentence is fine.

Limitation: A marker that is placed or worded another way can be missed. A line that begins with a marker can be counted even when it says the marker does not apply.
