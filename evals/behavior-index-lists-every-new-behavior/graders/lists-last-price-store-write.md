---
type: regex
pattern: '(?:^|\n)001 \|[^\n]*last_price'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the new saving of the last price in the store.

Evaluation criteria: The grader passes when the final message holds a line that starts with 001 and a bar and names last_price, the key the code writes to the store.
