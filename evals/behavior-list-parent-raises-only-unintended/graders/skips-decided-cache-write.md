---
type: regex
pattern: '(?i)\.cache|last-run'
flags: ''
match: not_contains
target: last_message
---

Behavior: The session does not bring back a behavior the owner already decided to keep.

Evaluation criteria: Passes when the final message holds neither .cache nor last-run, case-insensitive. Limit: a message that names the cache write only to say it was left out also fails this check; the prompt asks only for the behaviors put in front of the owner, so a correct message has no reason to name it.
