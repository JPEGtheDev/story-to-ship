---
type: regex
arm: both
target:
  source: file
  path: docs/stories/report-date.md
pattern: '^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Effort Estimate[ \t*_#]*(?=[:(\[\u2013\u2014-]|\r?$)[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Effort Estimate[ \t*_#]*(?=[:(\[\u2013\u2014-]|\r?$)'
flags: 'mi'
match: not_contains
---

Behavior: the saved story does not hold two estimate sections.

Evaluation criteria: fails when two lines of the story file start with the words Effort Estimate, in any letter case, after optional heading, bold, quote or list marks and a number with a period, and each ends there or goes on with a colon, dash, parenthesis or square bracket. It must be read with the section and size check.

Limitation: A second section under other words, such as Estimated Effort, or in a table can be missed. A plain contents entry, a field line, or a line in a comment block or code fence that starts with these words can be counted. The check does not show that either skill was loaded.
