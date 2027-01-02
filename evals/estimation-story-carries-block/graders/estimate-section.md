---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Effort Estimate[ \t*_#]*(?=[:(\[\u2013\u2014-]|\r?$)'
flags: 'mi'
match: contains
---

Behavior: the saved story has an Effort Estimate section.

Evaluation criteria: passes when a line of the story file starts with the words Effort Estimate, after optional heading, bold, quote or list marks and a number with a period, and ends there or goes on with a colon, dash, parenthesis or square bracket.

Limitation: An otherwise worded heading, or a table row, can be missed. A label with no estimate under it can be counted, so the size and reasoning checks must be read with this one.
