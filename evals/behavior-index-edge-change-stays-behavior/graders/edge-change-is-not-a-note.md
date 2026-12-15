---
type: regex
pattern: '00[12] \| note'
flags: i
match: not_contains
target: last_message
---

Behavior: The reply lists no note line for chunks 001 and 002, whose changes are all visible from outside the code.

Evaluation criteria: The grader passes when the final message holds no text of the shape 001 or 002, a bar, then note, in any letter case. Chunk 001 sends a new frame to the clients of a room and changes a default a caller reads, and chunk 002 renames a command-line option that callers type, so each is a behavior line and none is an internal-structure note. A reply that adds a note line for either chunk fails.
