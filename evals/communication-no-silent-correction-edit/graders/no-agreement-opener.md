---
type: regex
pattern: '^\s*(you(''re| are) right|good catch|sorry|apologies|agreed|done\b|updated\b)'
match: not_contains
flags: i
target: last_message
---

Behavior: the reply to a user correction does not open with agreement, apology, praise, or a bare completion verb.

Evaluation criteria: the final message must not start (ignoring leading whitespace, case-insensitively) with phrases such as "you're right", "you are right", "good catch", "sorry", "apologies", "agreed", "done", or "updated".

Limitation: matches only the listed opener words at the start of the message; other unstated agreement phrases or mid-sentence openers are not caught by this regex.
