---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[^A-Za-z\r\n\u2028\u2029]*Effort Estimate[ \t*_#]*(?=[:(\[\u2013\u2014-]|\r?$)'
flags: 'mi'
match: contains
---

Behavior: the saved story has a line that opens with the words Effort Estimate.

Evaluation criteria: passes when a line of the story file has the words Effort Estimate, in any letter case, with none of the letters A to Z before them on that line, and after any blanks, stars, underscores or hashes the line ends or goes on with a colon, dash, opening parenthesis or opening square bracket.

Limitation: Only that opening is judged, not the size or the reasoning, so a label with no estimate under it can be counted. An otherwise worded heading, or a table row, can be missed.
