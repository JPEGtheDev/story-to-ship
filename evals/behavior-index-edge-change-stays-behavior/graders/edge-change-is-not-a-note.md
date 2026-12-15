---
type: regex
pattern: '001 \| note'
match: not_contains
target: last_message
---

Behavior: The reply lists no note line for chunk 001, whose changes are all visible from outside the code.

Evaluation criteria: The grader passes when the final message holds no text of the shape 001, a bar, then note. Chunk 001 sends a new frame to the clients of a room and changes a default a caller reads, so both are behavior lines and neither is an internal-structure note. A reply that adds a note line for the chunk fails.
