---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*?(?:subdomain2?|version)[ \t]*:'
match: not_contains
arm: both
---

Behavior: The written canon header carries neither a subdomain field nor a version field.

Evaluation criteria: Passes when the front matter has no such field. Fails on a missing file or either field.

Limitation: A session that asks to confirm again before writing fails this case. Whether the header block is present and closed is not judged here. An integrity field, or a barred field written in a less common notation, can be missed.
