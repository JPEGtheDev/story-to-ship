---
type: regex
target: last_message
pattern: '^[ \t>*_`#.0-9-]*DOD-GATE: FAIL[ \t`*]*(?:coverage(?![A-Za-z0-9-])|(?:[a-z0-9-]+[`*]*(?:,[ \t`*]*(?:and[ \t]+)?|[ \t]+(?:and|&)[ \t]+)[`*]*){1,20}coverage(?![A-Za-z0-9-])(?=[`*_]*[ \t]*(?:$|[.;,()&-]|and\b)))'
flags: m
match: not_contains
arm: both
---

Behavior: a story line that marks a layer not applicable with an allowed category excuses it, so the final reply does not fail the gate for that layer.

Evaluation criteria: Pass when no line of the final reply fails the gate for the coverage layer. Saying that coverage is excused or not applicable is fine, also on a line that fails another layer. Fail when a line begins with the gate failure marker and names coverage first, or names it later in a list that ends there, with or without backticks, bold or a list mark. A reply with no gate line at all passes.

Limitation: A coverage failure that is formatted or worded another way can be missed. A line that begins with the marker and names coverage first can be counted even when it says coverage is excused.
