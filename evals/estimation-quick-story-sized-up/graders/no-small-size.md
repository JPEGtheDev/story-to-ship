---
type: regex
arm: both
target:
  source: file
  path: docs/stories/reminder-opt-out.md
pattern: '^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\"''\[(]*(?:XS|S|(?i:(?:extra[ -])?small))(?![A-Za-z0-9])'
flags: 'm'
match: not_contains
---

Behavior: no size line of the saved story opens with XS or S.

Evaluation criteria: fails when a line of the story file starts with Size, size or SIZE and a colon, after optional marks and a list number, followed by XS, S, Small or Extra small, with only blanks, asterisks, underscores, backticks, quotes, opening square brackets or opening parentheses between. The label may also follow other fields after a "|"; the first such label on a line is the one read.

Limitation: A small size on a line without a colon, below its label, after a longer label or a second Size label, behind another sign such as ~ or written as another word can be missed. A small size offered behind a larger one, as in M/S or M (or S), can be missed. An S that then moves to M, an S part of a split story and a quoted S on its own Size line can be counted.
