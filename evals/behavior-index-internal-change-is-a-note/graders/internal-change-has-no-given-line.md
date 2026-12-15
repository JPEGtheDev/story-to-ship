---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \| Given'
match: not_contains
target: last_message
---

Behavior: The reply lists no behavior line for the chunk whose only change is the type of an internal lock.

Evaluation criteria: The grader passes when no line of the final message starts with 001, a bar, then Given. Chunk 001 swaps a lock for a semaphore of one permit, and the return values, the stored data and the messages stay the same for every caller, so only a note line is right. A list marker, backtick or quote mark before the line is allowed in the match, so a bulleted Given line fails too.
