---
type: regex
target: last_message
pattern: '^[ \t>*_#.0-9()+|\[\]xX-]*DOD-GATE: FAIL[ \t`*]*(?:[Cc]overage(?![\w-])|(?:[a-z0-9]+(?:-[a-z0-9]+)*(?:,[ \t]*(?:and +)?| +and +))+coverage(?=[ \t]*\.?$))'
flags: m
match: not_contains
arm: both
---

Behavior: a story line that marks a layer not applicable with an allowed category excuses it, so no bare gate failure marker line of the final reply names the coverage layer first or ends a list of layers with it.

Evaluation criteria: Pass when no line of the final reply is a coverage failure line. Such a line starts with the gate failure marker, possibly after spaces, quoting, bold, a heading, a list mark, a checkbox or a table bar, and either names coverage first, or names it last in a list joined by commas or the word and, with nothing after it but an optional period. Bold or backticks between the marker and the first name do not excuse it. A line that says more after coverage at the end of a list, and a line that begins with a backtick, do not fail. A reply with no gate line at all passes.

Limitation: A coverage failure can be missed when it is formatted another way, such as bold around a whole list, or is listed or worded another way. A line that names coverage first can be counted even when it says coverage is excused.
