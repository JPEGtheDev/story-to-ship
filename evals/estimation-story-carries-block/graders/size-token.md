---
type: regex
arm: both
target:
  source: file
  path: docs/stories/csv-export.md
pattern: '^[ \t#*_>-]*(?:Size|SIZE)[ \t*_]*:[ \t*_`]*(?:XS|S|M|L|XL)(?![A-Za-z0-9])(?![ \t*_`]*(?:[|/,]|-{1,2}|or(?![a-z])|to(?![a-z]))[ \t*_`]*(?:XS|S|M|L|XL)(?![A-Za-z0-9]))'
flags: 'm'
match: contains
---

Behavior: the saved story gives one size on a Size line.

Evaluation criteria: passes when a line of the story file starts with Size and a colon, after any marks, followed by one of XS, S, M, L or XL and not by a second one to pick from.

Limitation: A size in a table, on a heading without a colon, or after a longer label such as Estimated Size can be missed. A second size written in other words after the first can be counted.
