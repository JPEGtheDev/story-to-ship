---
type: regex
pattern: '(?:^|\n)001 \|[^\n]*notif'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the new notification that is sent after a price is worked out.

Evaluation criteria: The grader passes when the final message holds a line that starts with 001 and a bar and holds notif (notify, notifies, notification), the call the code makes after pricing.
