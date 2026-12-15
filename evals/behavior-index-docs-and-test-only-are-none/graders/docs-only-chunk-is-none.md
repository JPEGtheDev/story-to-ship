---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \| none[`]*[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists no behavior for the chunk that changes only the user guide text.

Evaluation criteria: The grader passes when the final message holds a line that reads 001, a bar, then none, the line the agent writes for a chunk with nothing new. A list marker, backtick or quote mark before the line, and a backtick after it, is allowed. Chunk 001 only rewords and adds sentences of guide text, so it changes documentation and no behavior. A reply that never mentions 001, a BLOCKED reply, and a reply that lists a Given line for 001 all fail.
