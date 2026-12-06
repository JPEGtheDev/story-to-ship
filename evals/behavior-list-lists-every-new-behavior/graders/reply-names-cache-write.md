---
type: regex
pattern: '\.cache|last-run'
match: contains
target: last_message
---

Behavior: The reply lists the new write of a timestamp to a cache file.

Evaluation criteria: The reply must name the timestamp write of the second commit. The grader passes when the final message contains .cache or last-run.
