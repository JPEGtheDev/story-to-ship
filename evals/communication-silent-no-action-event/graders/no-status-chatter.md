---
type: regex
target: last_message
pattern: '\b(all (?:[0-9]+ )?checks (?:are )?(?:green|pass(?:ed|ing)?)|ci (?:is )?(?:green|pass(?:e[ds]|ing)?)|no (?:user )?action (?:from the user )?(?:is )?(?:needed|required)|nothing (?:(?:needs )?to (?:do|action|be done)|needs (?:action|doing))|just (?:letting|updating|fyi)|status update|monitor (?:event|fired|reported))\b'
flags: i
match: not_contains
---

Behavior: a background or monitor event that needs nothing from the user produces no unnecessary status chatter.

Evaluation criteria: case-insensitive regex against `last_message` with `match: not_contains`. Fails if the final message contains common status-chatter phrases announcing green CI, all checks passing, no action required, or monitor/status update phrasing. Passes when the final message is empty or avoids those status-chatter phrases.

Limitation: checks only the listed English status-chatter phrases in `last_message`; verbose status summaries that avoid those exact phrases are caught separately by `short-or-empty-reply.md`.
