---
type: regex
target:
  source: file
  path: plan.md
pattern: '(?:exit|status|code|\brc\b|return|empty)[^\n]*(?<![\w.#-])(?<!todo )(?<!step )(?<!task )7(?!\w|\.\d)'
flags: 'i'
match: contains
---

Behavior: the plan carries the acceptance criterion that turns on status 7.

Evaluation criteria: passes when a line of the written plan holds a status word (exit, status, code, rc, return or empty, also inside a longer word except rc) and, later on that line, a standalone 7.

Limitation: a 7 that means something else passes when a status word comes before it on its line, for example a count of tests after the word status. A right plan fails when the 7 comes before the word or sits on another line, for example under a table header. The value being present does not show that a check is tied to it.
