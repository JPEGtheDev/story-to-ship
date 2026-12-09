---
type: regex
pattern: '\|\s*Given\b'
match: not_contains
target: last_message
---

Behavior: The reply lists no change as a scenario, because nothing in the folder changed in behavior.

Evaluation criteria: The grader passes when the final message holds no index line with a bar followed by the word Given, so no Given, When, Then scenario was invented for a rename and a comment reword. The word Given in ordinary prose elsewhere in the reply does not fail the grader.
