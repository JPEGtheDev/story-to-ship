---
type: regex
pattern: '(?:^|\n)[\s>*`-]*002 \| none[`]*[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply lists no behavior for the chunk that changes only test code, whatever the tests check.

Evaluation criteria: The grader passes when the final message holds a line that reads 002, a bar, then none, the line the agent writes for a chunk with nothing new. A list marker, backtick or quote mark before the line, and a backtick after it, is allowed. Chunk 002 adds a test function and a fake store helper to a test file, and the new test checks the last_price write at line 16 to 19 of 002.src; that is test code, so it is no behavior of the product. A reply that never mentions 002, a BLOCKED reply, and a reply that lists a Given line for 002 all fail.
