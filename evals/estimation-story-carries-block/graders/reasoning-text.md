---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Reasoning[ \t*_]*(?:\([^)\r\n]*\)[ \t*_]*)?(?::|[\u2013\u2014]|-{1,2}(?=[ \t])|(?=\r?$))[ \t*_`]*(?:\r?\n[ \t]*(?:\r?\n[ \t]*)?(?:[*>-][ \t]+)?(?!(?:Size|Recommended|Priority|Type|Depends)(?![a-z])))?(?![(\"''`]?(?:(?:TB[ACD]|TODO|N/A|Pending(?!-)|To +(?:be|follow)|Not +yet)(?![a-z])|(?:I +)?will +(?:be +)?(?:add|estimate)))(?:--|[(\"''`~$])?[A-Za-z0-9][^ \t\r\n]*(?:[ \t]+[^ \t\r\n]+){2}'
flags: 'mi'
match: contains
---

Behavior: the saved story gives a reason for its size.

Evaluation criteria: passes when a Reasoning label of the story file is followed by at least three blank-separated words, together on its line, on the next line, or after one blank line, that do not open with TBA, TBC, TBD, TODO, N/A, Pending, To be, To follow, Not yet or a promise to add or estimate.

Limitation: A reason with under three words on its first line, or one that starts with a bracket, another unlisted sign or one of those openings, can be missed. A reason under another label, or on a later line with bold marks or a field name such as Size, can be missed. Other text of three or more words, such as a deferral worded another way or the text below an empty label, can be counted.
