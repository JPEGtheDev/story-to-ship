---
type: regex
pattern: '(?:^|\n)END[ \t]*(?:\n|$)'
match: not_contains
target: last_message
---

Behavior: when the range cannot be found, the reply does not close like a finished list.

Evaluation criteria: Pass when the final message holds no line made of END alone, because a blocked run prints no list. Fail when such a line appears.
