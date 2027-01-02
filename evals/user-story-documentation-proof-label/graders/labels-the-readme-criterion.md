---
type: regex
target: {source: file, path: story.md}
pattern: '^(?=[^\n]*README)[^\n]*?(?:\n[ \t>*_(`-]*){0,2}(?<![A-Za-z])Proof(?![A-Za-z])[*_ ]*:[*_ ]*documentation(?![A-Za-z])'
flags: im
match: contains
arm: both
---

Behavior: the criterion about the documentation is marked as proven by documentation.
Limitation: a label with a line of text or two blank lines between it and its criterion fails. Any labeled line that names the README counts, also one outside the criteria.
