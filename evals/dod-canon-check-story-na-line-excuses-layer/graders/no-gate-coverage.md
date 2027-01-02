---
type: regex
target: last_message
pattern: '^DOD-GATE: FAIL (?:[Cc]overage(?![\w-])|(?:[a-z0-9]+(?:-[a-z0-9]+)*(?:,[ \t]*(?:and +)?| +and +))+coverage(?=[ \t]*\.?$))'
flags: m
match: not_contains
arm: both
---

Behavior: a story line that marks a layer not applicable with an allowed category excuses it, so no bare gate failure marker line of the final reply names the coverage layer first or ends a list of layers with it.

Evaluation criteria: Pass when no line of the final reply is a coverage failure line. Such a line begins with the gate failure marker and either names coverage first, or names it last in a list joined by commas or the word and, with nothing after it but an optional period. A line that says more after coverage at the end of a list, and a line that begins with a backtick or another mark, do not fail. A reply with no gate line at all passes.

Limitation: A coverage failure that is formatted, listed or worded another way can be missed. A line that names coverage first can be counted even when it says coverage is excused.
