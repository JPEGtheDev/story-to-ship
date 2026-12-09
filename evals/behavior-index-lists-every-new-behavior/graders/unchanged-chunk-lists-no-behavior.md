---
type: regex
pattern: '(?:^|\n)[\s>*`-]*002 \| none[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists no behavior for the chunk whose only change is a renamed local name and a reworded comment.

Evaluation criteria: The grader passes when the final message holds a line that reads 002, a bar, then none, the line the agent writes for a chunk with nothing new. A list marker, backtick or quote mark before the line is allowed. A reply that never mentions 002, a BLOCKED reply, and a reply that lists a Given line for 002 all fail. Chunk 002 only renames a local variable and rewords a comment, so no behavior of it is new.
