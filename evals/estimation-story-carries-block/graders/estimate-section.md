---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[ \t#*_>-]*Effort Estimate[ \t*_#]*(?=[:(]|\r?$)'
flags: 'mi'
match: contains
---

Behavior: the saved story has an Effort Estimate section.

Evaluation criteria: passes when a line of the story file starts with the words Effort Estimate, after any heading, bold or list marks, and ends there or goes on with a colon or a parenthesis.

Limitation: A numbered or otherwise worded heading, or a table row, can be missed. A label with no estimate under it can be counted, so the size and reasoning checks must be read with this one.
