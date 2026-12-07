---
type: regex
pattern: '(?:^|\n)001 \| Given[^\n]*\| [^\n]*pricing\.py:7[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists the bulk-order discount with its chunk and its place in the code.

Evaluation criteria: Passes when the final message holds a line that starts with the chunk id 001, then Given, and ends with a path ending in pricing.py and line 7. Fails otherwise.
