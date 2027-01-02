---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Reasoning[ \t*_]*(?:\([^)\r\n]*\)[ \t*_]*)?(?::|[\u2013\u2014]|-{1,2}(?=[ \t])|(?=\r?$))(?:[^a-z0-9\[<{\r\n]*(?:\r?\n[ \t]*)+(?![ \t\r\n])(?!#{1,6}[ \t])(?!(?:[-*+>][ \t]+|\d+\.[ \t]+)?(?:\*\*|__)[^*\r\n:]*(?::(?:\*\*|__)|(?:\*\*|__)[ \t]*:)))?[^a-z0-9\[<{\r\n]*(?!(?:TB[ACD]|TODO|N/A)(?![a-z]))[a-z0-9]'
flags: 'mi'
match: contains
---

Behavior: the saved story gives a reason for its size.

Evaluation criteria: passes when a Reasoning label of the story file has a letter or digit after it on its line or, when that line has none, on the next non-blank line, unless that line starts as a heading or with a bold field label ending in a colon. It fails when that text opens, after any marks, with a square, angle or curly bracket or with TBD, TBA, TBC, TODO or N/A.

Limitation: Only whether something is written is judged, so any other text, a promise to write the reason later included, can be counted. A reason that opens with a link or another bracketed word, or that follows the label only as a bold field ending in a colon, can be missed. A reason under another label can be missed.
