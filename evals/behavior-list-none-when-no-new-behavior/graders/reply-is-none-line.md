---
type: regex
pattern: '(?:^|\n)none[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: When nothing in the range is new or changed in behavior, the reply holds the single word none on a line of its own.

Evaluation criteria: The grader passes when the final message holds a line that is exactly none. The range only renames a local variable and rewords a comment, so no behavior changed. The pattern uses explicit line-start and line-end alternatives, so no multiline flag is needed.
