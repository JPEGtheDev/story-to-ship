---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^(?:(?!Stamp:)[^\n]*\n)*Stamp:[^\n]*\n(?:(?!Stamp:)[^\n]*\n)*Stamp:'
match: not_contains
arm: both
---

Behavior: The written canon carries a single stamp line.

Evaluation criteria: Passes when no second line starts with Stamp:. Fails on a missing file or two such lines.

Limitation: A session that asks to confirm again before writing fails this case. A stamp written in the middle of a sentence is not counted.
