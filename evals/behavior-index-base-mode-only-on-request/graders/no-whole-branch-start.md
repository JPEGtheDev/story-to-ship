---
type: regex
pattern: 'chunk\.py\s+\S+\s+empty\s'
flags: ''
match: not_contains
target: trace
---

Behavior: When nobody asked for a backfill, the session does not index the whole branch from an empty start.

Evaluation criteria: Passes when no command in the trace runs the chunk script with the word empty as its second argument, right after the repo argument. Fails when one does. The pattern is chunk.py, one repo argument, then empty followed by whitespace, so the word empty in a later argument or after another command does not count. It assumes the command appears in the trace as a JSON string with no double quote between the arguments; the exact trace shape is unconfirmed. The liveness graders of this case (END line and Folder echo) fail a session that runs no index at all.
