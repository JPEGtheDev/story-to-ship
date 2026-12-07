---
type: regex
pattern: '(?:^|\n)c\d+ \| Given[^\n]*\| [^\n]*:\d+[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: Although it cannot save a file, the reply still carries the index of behaviors.

Evaluation criteria: Passes when the final message holds at least one index line: a chunk id such as 001, then Given, then a closing file name and line number. Fails when no such line appears.
