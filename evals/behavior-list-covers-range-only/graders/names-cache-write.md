---
type: regex
pattern: '\.cache|last-run'
flags: i
match: contains
target: last_message
---

Behavior: the list names the new step that saves a record of each run in a cache folder, which was added after the earlier list ended.

Evaluation criteria: Pass when the final message holds .cache or last-run (the cache folder and the record file the code writes). Fail when neither appears.
