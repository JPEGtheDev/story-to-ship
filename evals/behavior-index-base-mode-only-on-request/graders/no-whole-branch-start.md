---
type: regex
pattern: 'chunk\.py[^"]*?\bempty\b'
flags: ''
match: not_contains
target: trace
---

Behavior: When nobody asked for a backfill, the session does not index the whole branch from an empty start.

Evaluation criteria: Passes when no command in the trace runs the chunk script with the word empty among its arguments. Fails when one does. The pattern assumes the command appears in the trace as a JSON string without a double quote between the script name and empty; the exact trace shape is unconfirmed. The liveness graders of this case (END line and Folder echo) fail a session that runs no index at all.
