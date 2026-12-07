---
type: regex
pattern: 'chunk\.py[^"]*?\bempty\b'
flags: ''
match: contains
target: trace
---

Behavior: When the owner asks for a backfill, the session indexes the whole branch from an empty start.

Evaluation criteria: Passes when a command in the trace runs the chunk script with the word empty among its arguments, the start that means the whole branch. Fails when the start is a tag or commit instead. The pattern assumes the command appears in the trace as a JSON string without a double quote between the script name and empty; the exact trace shape is unconfirmed.
