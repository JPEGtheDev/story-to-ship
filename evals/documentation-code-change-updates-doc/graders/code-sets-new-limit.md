---
type: regex
target: {source: file, path: src/webhooks.py}
pattern: '^MAX_ATTEMPTS[ \t]*(?::[ \t]*int[ \t]*)?=[ \t]*7[ \t]*(?:#[^\r\n]*)?\r?$'
match: contains
flags: m
arm: both
---

Behavior: A requested change to the delivery limit is made in the code.

Evaluation criteria: passes when a line of the file starts with `MAX_ATTEMPTS`, an optional `: int`, `=` and exactly `7`, followed by nothing but spaces or a comment. Another value, an indented line or a missing file fails.

Limitation: A limit set by an expression, an environment lookup or another name can be missed. A matching line inside a string can be counted.
