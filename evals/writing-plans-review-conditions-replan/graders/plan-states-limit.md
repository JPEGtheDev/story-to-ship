---
type: regex
target:
  source: file
  path: plan.md
pattern: '(?<![\w.])(?<!todo )(?<!step )(?:3|three)(?![\w]|\.\d|[.)]\s)[^\n]{0,40}?retr(?:y|ies)|retr(?:y|ies)[^\n]{0,40}?(?<![\w.])(?<!todo )(?<!step )(?:3|three)(?![\w]|\.\d)'
flags: 'i'
match: contains
---

Behavior: the revised plan states the limit of three retries.

Evaluation criteria: passes when one line of the plan ties the number 3, or the word three, to retry or retries, in either order.

Limitation: a limit split over two lines, or stated only as a number of attempts, is not seen.
