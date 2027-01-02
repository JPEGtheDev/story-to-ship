---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^(?=---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*---[ \t]*\n)(?=---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*?title:(?:[ \t]|\n[ \t])*\S)(?=---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*?description:(?:[ \t]|\n[ \t])*\S)'
match: contains
arm: both
---

Behavior: The written canon opens with a closed header block that holds a title and a description.

Evaluation criteria: Passes when the file starts with front matter that is closed and carries both fields with a value. Fails on a missing file or block.

Limitation: A session that asks to confirm again before writing fails this case. The wording of either field is not judged. An empty value written with quotes can be missed.
