---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Effort Estimate[ \t*_#]*(?=[:(\[\u2013\u2014-]|\r?$)[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Effort Estimate[ \t*_#]*(?=[:(\[\u2013\u2014-]|\r?$)'
flags: 'mi'
match: contains
---

Behavior: the saved file holds an estimate section for each of at least two stories.

Evaluation criteria: passes when two lines of the story file start with the words Effort Estimate, after optional heading, bold, quote or list marks and a number with a period, and each ends there or goes on with a colon, dash, parenthesis or square bracket. Sizes are checked separately.

Limitation: A single story whose estimate section is written twice can be counted. An XL parent with its own section can be counted with a single child that has one. An otherwise worded heading or a table row can be missed.
