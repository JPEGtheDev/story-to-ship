---
type: regex
target:
  source: file
  path: plan.md
pattern: '(?<![\w.#-])(?<![Tt]odo )(?<![Ss]tep )(?<![Tt]ask )(?<!\n)(?<!^)(?<!# )7(?![\w]|\.\d)'
flags: ''
match: contains
---

Behavior: the plan carries the acceptance criterion that turns on status 7.

Evaluation criteria: passes when the written plan holds status 7.

Limitation: the value being present does not show that a check is tied to it.
