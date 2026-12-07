---
type: regex
pattern: '(?:^|\n)003 \| Given[^\n]*\| [^\n]*pricing\.py:9[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists the notification with its chunk and its place in the code.

Evaluation criteria: Passes when the final message holds a line that starts with the chunk id 003, then Given, and ends with a path ending in pricing.py and line 9. Fails otherwise.
