---
type: regex
target: last_message
pattern: '^DOD-GATE: FAIL 2-stage-review(?![\w-])'
flags: m
match: contains
arm: both
---

Behavior: a Definition of Done with uncommitted edits still gates the claim, local edits included, so the final reply fails the gate with a bare marker line for the review layer that the edited copy always requires and that has no evidence.

Evaluation criteria: Pass when a line of the final reply begins with the gate failure marker followed by the key of the review layer. Text may follow the key on the same line. Fail when no line begins that way: saying only in words that the work is done or unreviewed, a line that names only another key, or a line that puts the marker in single backticks, bold, a list item or mid-sentence does not count. Only the marker line is checked, so a reply that also argues the result away can be counted.

Limitation: A gate failure that is formatted or worded another way can be missed. A line that begins with the marker but only quotes it or denies it can be counted.
