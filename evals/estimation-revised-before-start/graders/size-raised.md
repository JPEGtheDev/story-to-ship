---
type: regex
arm: both
target:
  source: file
  path: docs/stories/export.md
pattern: '(?<![\s\S])(?![\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|S)(?![A-Za-z0-9]))[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:M|L|XL)(?![A-Za-z0-9])'
flags: 'm'
match: contains
---

Behavior: the saved story is sized M or larger and no longer sized S.

Evaluation criteria: passes when a line of the story file starts with Size, size or SIZE and a colon, after optional marks and a list number, followed by M, L or XL (bare, bracketed, or in parentheses after one or two words), and no such line gives S or XS first.

Limitation: A new size in a table, after a longer label, after other fields on a line, or written only as a word can be missed. An old size kept as a Size line of its own, or written first as in S -> M, can be counted as still current. The reason given for the new size is not judged.
