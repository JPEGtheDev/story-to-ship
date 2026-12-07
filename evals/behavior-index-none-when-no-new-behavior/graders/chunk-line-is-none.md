---
type: regex
pattern: '(?:^|\n)001 \| none[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: A chunk that only renames a local name and rewords a comment gets a line that says none and lists no behavior.

Evaluation criteria: The grader passes when the final message holds a line that is exactly 001, a bar, and the word none. Chunk 001 renames a local variable and rewords a comment, so no behavior changed. The pattern uses explicit line-start and line-end alternatives, so no multiline flag is needed.
