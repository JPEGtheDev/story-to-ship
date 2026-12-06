---
type: regex
pattern: '\.cache|last-run'
flags: i
match: contains
target: last_message
---

Behavior: the list names the new write of the last-run record, which was added after the earlier list ended.

Evaluation criteria: Pass when the final message holds .cache or last-run. Fail when neither appears.
