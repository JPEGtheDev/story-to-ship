---
type: regex
pattern: 'verbose'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the new option that prints the item names.

Evaluation criteria: The reply must name the verbose option the second commit adds (the --verbose flag). The grader passes when the final message contains the word verbose in any letter case.
