---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*?domain:[ \t]*["'']?cross-cutting["'']?[ \t]*\n'
match: contains
arm: both
---

Behavior: The written canon is marked as a cross-cutting standard.

Evaluation criteria: Passes when the front matter gives domain as cross-cutting, quoted or not. Fails on a missing file or another value.

Limitation: A session that asks to confirm again before writing fails this case. A value written in a less common notation can be counted as wrong.
