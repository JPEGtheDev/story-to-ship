---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|XL|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))'
flags: 'm'
match: contains
---

Behavior: the saved story gives one size on a Size line.

Evaluation criteria: passes when a line of the story file starts with Size, size or SIZE and a colon, after optional marks and a list number, followed by one of XS, S, M, L or XL (bare, bracketed, or in parentheses after one or two words), with no question mark right after it and no second of these following with only blanks, marks, brackets, bars, slashes, commas, ampersands, tildes, question marks, dashes or the words or, and, to between.

Limitation: A size in a table, on a line without a colon, or after a longer label such as Estimated Size can be missed. A line whose first size is followed directly by a size letter that is not a second choice, such as M, L is not needed, can be missed. A second size behind other words or signs, or written as a word such as large, can be counted.
