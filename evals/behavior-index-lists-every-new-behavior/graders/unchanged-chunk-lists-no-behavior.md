---
type: regex
pattern: '002 \| Given'
match: not_contains
target: last_message
---

Behavior: The reply lists no behavior for the chunk whose only change is a renamed local name and a reworded comment.

Evaluation criteria: The grader passes when the final message holds no line that starts with 002 followed by a bar and Given. Chunk 002 only renames a local variable and rewords a comment, so no behavior of it is new.
