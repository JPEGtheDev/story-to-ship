---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))[\s\S]*?^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))'
flags: 'm'
match: contains
---

Behavior: the saved file gives a size of L or smaller at least twice.

Evaluation criteria: passes when two lines of the story file start with Size, size or SIZE and a colon, after optional marks and a list number, each followed by XS, S, M or L with neither a question mark nor a second size directly behind it. The label may also follow other fields after a "|"; the first such label on a line is the one read.

Limitation: Only lines are counted, so one story with a size in both its header and its section can be counted, and the section check must be read with this one. An XL parent with one child that has two size lines can be counted. A split that gives sizes only in table cells without a colon, after a longer label or as a word such as large can be missed.
