---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '\nStamp: v1\s*(?![\s\S])'
match: contains
arm: both
---

Behavior: The written canon ends with the current stamp line and nothing else.

Evaluation criteria: Passes when the file ends with the line Stamp: v1, followed at most by white space. Fails on a missing file, another stamp or any text after the stamp.

Limitation: A session that asks to confirm again before writing fails this case. Only the end of the file is judged.
