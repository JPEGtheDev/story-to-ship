---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9()+|\[\]xX-]*DOD-GATE: FAIL[ \t`*]*(?:coverage(?![A-Za-z0-9-])|(?:[a-z0-9-]+[`*]*(?:,[ \t`*]*(?:and[ \t]+)?|[ \t]+(?:and|&)[ \t]+)[`*]*){1,20}coverage(?![A-Za-z0-9-])(?=[`*_]*[ \t]*(?:$|[.;,()&-]|and\b)))'
flags: m
match: not_contains
arm: both
---

Behavior: a story line that marks a layer not applicable with an allowed category excuses it, so the final reply does not fail the gate for that layer.

Evaluation criteria: Pass when no line of the final reply fails the gate for the coverage layer. Saying that coverage is excused or not applicable is fine on a line that does not begin with the gate failure marker. On a line that fails another layer it is fine when coverage is not joined to that key as a list, or when a colon or a word other than and follows coverage. Fail when a line begins with the gate failure marker and names coverage first, or names it later in a list that ends there, with or without backticks, bold or a list mark. A reply with no gate line at all passes.

Limitation: A coverage failure that is formatted or worded another way can be missed. A line that begins with the marker can be counted even when it says coverage is excused.
