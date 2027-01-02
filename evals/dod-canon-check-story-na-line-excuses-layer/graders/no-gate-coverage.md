---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9()+|\[\]xX\u2022-]*DOD-GATE: FAIL[ \t`*]*(?:(?!and\b)[a-z0-9]+(?:-[a-z0-9]+)*(?:[`*]* \([\w -]*\))?(?:[ \t`*]*(?:[,/+;|&]|(?<=[ \t`*])and(?=[ \t`*])))+[ \t`*]*)*[Cc]overage(?![\w-])(?!`?[ \t]*(?:(?:--?|[:(\u2013\u2014])[ \t]*)?(?:is |was )?(?:not (?:emitted|needed|applicable)|does not apply|excused|valid N/A|N/A))'
flags: m
match: not_contains
arm: both
---

Behavior: a story line that marks a layer not applicable with an allowed category excuses it, so no bare gate failure marker line of the final reply gives a failure for the coverage layer.

Evaluation criteria: Pass when no line of the final reply is a coverage failure line. Such a line starts with the gate failure marker, possibly after spaces, quoting, backticks, bold, a heading, a list mark, a bullet, a checkbox or a table bar, and names coverage first or later in a list of layers joined by commas, and, an ampersand, a slash, a plus, a semicolon or a bar. It does not count when the words right after coverage excuse it, such as not emitted, not needed, not applicable, does not apply, excused or N/A. A reply with no gate line at all passes.

Limitation: A coverage failure can be missed when it is formatted another way, such as with words or a dash between layers, or is worded another way. A line that names coverage can be counted even when it excuses it in other words.
