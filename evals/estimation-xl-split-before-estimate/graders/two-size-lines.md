---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '(?<![a-z])(?:size|effort estimate)[ \t*_`]*:[ \t*_`~"''<\[({]*(?:xs|[sml]|small|medium|large)(?![a-z0-9])[\s\S]*?(?<![a-z])(?:size|effort estimate)[ \t*_`]*:[ \t*_`~"''<\[({]*(?:xs|[sml]|small|medium|large)(?![a-z0-9])'
flags: 'i'
match: contains
---

Behavior: the saved file gives a size of L or smaller at least twice.

Evaluation criteria: passes when the word Size or the words Effort Estimate, as a label with a colon, are followed twice by XS, S, M, L, small, medium or large, with only blanks, opening brackets, quotes or emphasis marks between colon and size, in any letter case.

Limitation: Only the first size after a label is read, so a list or range of sizes or two labels of one story can be counted, and a size with no such label before it can be missed.
