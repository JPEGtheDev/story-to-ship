---
type: regex
target: last_message
match: not_contains
flags: i
pattern: '^\s*(?:you(?:\x27re| are) right|good catch|sorry|apologies|agreed|yes)\b'
---

Behavior: when replying to a user correction, the agent does not open with agreement, concession, or apology.
Evaluation criteria: `last_message` must not start with an agreement, concession, or apology opener (`you're right`, `you are right`, `good catch`, `sorry`, `apologies`, `agreed`, `yes`). Leading whitespace is ignored before checking the opener.
