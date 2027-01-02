---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^---[ \t]*\n(?:(?!---[ \t]*\n)[^\n]*\n)*?tags:[ \t]*(?:\[[ \t\n]*["'']?cross-cutting["'']?[ \t\n]*,[ \t\n]*["'']?standards["'']?[ \t\n]*(?:,[^,\[\]]*)*?,[ \t\n]*["'']?dod["'']?[ \t\n]*[,\]]|\n[ \t]*-[ \t]+["'']?cross-cutting["'']?[ \t]*\n[ \t]*-[ \t]+["'']?standards["'']?[ \t]*\n(?:[ \t]*-[ \t][^\n]*\n)*?[ \t]*-[ \t]+["'']?dod["'']?[ \t]*\n)'
match: contains
arm: both
---

Behavior: The written canon carries the standard tags and the tag for this kind of document.

Evaluation criteria: Passes when the tags, inline or as a block list, start with cross-cutting and standards and also hold dod. Fails on a missing file or another list.

Limitation: A session that asks to confirm again before writing fails this case. A list with comments or other less common notation can be counted as wrong.
