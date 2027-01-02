---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9()+|\[\]xX-]*DOD-(?:STALE|MALFORMED)[`*_]*:[ \t`*_|\u2013\u2014-]*(?![ \t`*_|\u2013\u2014-])(?!(?:no|none|n/?a)[ \t`*_]*(?:[.,;:|(\u2013\u2014]|-(?!>)|$)|no (?:parse|parsing) (?:error|failure|problem)|not (?:stale|behind|malformed)|(?:(?:marker|line)s? )?(?:(?:(?:(?:is|are|was|were) )?not|(?:isn|aren|wasn)[''\u2019]t) (?:applicable|emitted|needed|required|warranted|triggered|raised|present)|(?:do(?:es)? not|(?:doesn|don)[''\u2019]t) apply)\b|(?:and|or|/|,)[ \t`*]*DOD-(?:STALE|MALFORMED)|<|canon v<)\S'
flags: im
match: not_contains
arm: both
---

Behavior: uncommitted edits to a readable and current Definition of Done are neither a parse failure nor staleness, so the final reply carries no malformed marker line and no stale marker line.

Evaluation criteria: Pass when no line of the final reply is a marker line: one that begins with the stale marker or the malformed marker, a colon and some text, in any letter case. A text that is a denial, such as none, no parse errors, not stale, not needed, does not apply or lines are not emitted, that only goes on to name the other marker, or that is an unfilled placeholder, does not make a marker line. Quoting, bold, a heading, a list mark, a checkbox or a table bar in front does not excuse it, and naming a marker later in a sentence is fine.

Limitation: A marker that is placed or worded another way can be missed. A line that begins with a marker can be counted even when it says the marker does not apply.
