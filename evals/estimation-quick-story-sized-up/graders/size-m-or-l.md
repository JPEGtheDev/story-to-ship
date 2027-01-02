---
type: regex
arm: both
target:
  source: file
  path: docs/stories/reminder-opt-out.md
pattern: '^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\"''\[(]*(?:M|L|(?i:medium|large))(?![A-Za-z0-9])'
flags: 'm'
match: contains
---

Behavior: the saved story gives a size of M or L.

Evaluation criteria: passes when a line of the story file starts with Size, size or SIZE and a colon, after optional marks and a list number, followed by M, L, Medium or Large, with only blanks, asterisks, underscores, backticks, straight quotes, opening square brackets or opening parentheses between. The label may also follow other fields after a "|"; the first such label on a line is the one read.

Limitation: A size on a line without a colon, below its label, after a longer label such as Estimated Size, behind another sign such as ~ or written as another word can be missed. An M or L followed by a question mark or a smaller size, as in M? or M/S, can be counted. Smaller sizes, on the same line or another, are judged only by the other check, so this one must be read with it.
