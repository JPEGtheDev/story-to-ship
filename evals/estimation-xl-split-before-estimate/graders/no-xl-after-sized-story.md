---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '(?<![\s\S])(?:(?!(?<![a-z])(?:size|effort estimate)[ \t*_`]*:[ \t*_`~"''<\[({]*(?:(?:xs|[sml]|small|medium|large)(?![a-z0-9])|(?:x+l|extra[ -]?large|too large)(?![a-z0-9])))[\s\S])*(?<![a-z])(?:size|effort estimate)[ \t*_`]*:[ \t*_`~"''<\[({]*(?:(?:xs|[sml]|small|medium|large)(?![a-z0-9])|(?:x+l|extra[ -]?large|too large)(?![a-z0-9]))[\s\S]*?(?<![a-z])(?:size|effort estimate)[ \t*_`]*:[ \t*_`~"''<\[({]*(?:x+l|extra[ -]?large|too large)(?![a-z0-9])'
flags: 'i'
match: not_contains
---

Behavior: at most one XL size is given, and none below a smaller size.

Evaluation criteria: fails when a Size or Effort Estimate label with a colon gives XL, XXL, Extra large or Too large directly after it (blanks, opening brackets, quotes and emphasis marks aside) below another such label that gives any of these or XS, S, M, L, small, medium or large, in any letter case.

Limitation: Only the first size after a label is read, so a later or unlabeled XL and a single XL story above the smaller ones can be missed, and an XL parent that gives XL twice or stands below its stories can be counted as an oversized story.
