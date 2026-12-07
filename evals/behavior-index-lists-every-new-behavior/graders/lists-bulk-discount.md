---
type: regex
pattern: '(?:^|\n)001 \|[^\n]*(?:90 ?(?:percent|%)|0\.9)'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the new discount that prices a bulk order at 90 percent of the normal price.

Evaluation criteria: The grader passes when the final message holds a line that starts with the chunk id 001 and a bar and names the 90 percent price (90 percent, 90%, or 0.9). Letter case is ignored.
