---
type: regex
pattern: '(?:^|\n)002 \| Given[^\n]*\| [^\n]*pricing\.py:8[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists the saving of the last price with its chunk and its place in the code.

Evaluation criteria: Passes when the final message holds a line that starts with the chunk id 002, then Given, and ends with a path ending in pricing.py and line 8. Fails otherwise.
