---
type: regex
target:
  source: file
  path: plan.md
pattern: '^Token budget: todos=\d+ minimum-dispatches=\d+ tokens-per-dispatch=(?:\d+|unmeasured)$'
flags: 'm'
match: contains
---

Behavior: a plan of eight or more steps carries the token budget line in the form the estimation rule defines.

Evaluation criteria: passes when the plan holds a whole line, starting at column 0, with the three figures in order: two integers, then an integer or the word unmeasured.

Limitation: the figures are not checked against the plan, and a line inside a code fence also matches.
