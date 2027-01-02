---
type: regex
arm: both
target:
  source: file
  path: docs/stories/export.md
pattern: '(?<![\s\S])(?![\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:(?![^\r\n\u2028\u2029]*(?<![A-Za-z0-9])(?:M|L|XL|[Mm]edium|[Ll]arge)(?![A-Za-z0-9])))[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:'
flags: 'm'
match: contains
---

Behavior: every size line of the saved story names M or larger.

Evaluation criteria: a size line is a line of the story file that starts, after optional marks and a list number such as 1., with Size, size or SIZE and a colon. Passes when there is at least one size line and each has M, L, XL, Medium, medium, Large or large as a whole word after the colon.

Limitation: Old and new values are not told apart, so S/M, S (M later) or M -> S can be counted as raised, and a line kept only to record the old size can be counted as current. A size in a table, after a longer label, later on a line or on the next line can be missed. The reason for the size is not judged, and a story edited in another checkout can be missed.
