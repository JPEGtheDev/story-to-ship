---
type: regex
pattern: '(?:^|\n)003 \| Given[^\n]*\| [^\n]*notify\.py:5[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists the notification with its chunk and its place in the code.

Evaluation criteria: Passes when the final message holds a line that starts with the chunk id 003, then Given, and ends with a path ending in notify.py and line 5. Fails otherwise.
