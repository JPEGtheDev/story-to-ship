---
type: regex
target: {source: file, path: story.md}
pattern: '^(?![^\n]*README)(?=[^\n]*(?:header|--csv|(?:per|each|every)[- ]week))[^\n]*?(?:\n[ \t>*_(`-]*){0,2}(?<![A-Za-z])Proof(?![A-Za-z])[*_ ]*:[*_ ]*documentation(?![A-Za-z])'
flags: im
match: not_contains
arm: both
---

Behavior: the criterion about what the tool does is not marked as proven by documentation.
Limitation: a behavior criterion that names no header, no --csv option and no per-week row can be missed, as can a label with a line of text or two blank lines between it and the line that holds those words. A line that also names the README is not judged. Any other labeled line with those words fails, also outside the criteria.
