---
type: regex
pattern: 'Given'
match: not_contains
target: last_message
---

Behavior: The reply lists no change as a scenario, because nothing in the folder changed in behavior.

Evaluation criteria: The grader passes when the final message does not contain the word Given anywhere, so no Given, When, Then line was invented for a rename and a comment reword.
