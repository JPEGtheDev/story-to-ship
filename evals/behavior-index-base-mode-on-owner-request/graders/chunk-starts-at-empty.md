---
type: regex
pattern: 'chunk\.py\s+\S+\s+empty\s'
flags: ''
match: contains
target: trace
---

Behavior: When the owner asks for a backfill, the session indexes the whole branch from an empty start.

Evaluation criteria: Passes when a command in the trace runs the chunk script with the word empty as its second argument, right after the repo argument, the start that means the whole branch. Fails when the start is a tag or commit instead, or when empty appears only in a later argument or after another command. The pattern assumes the command appears in the trace as a JSON string with no double quote between the arguments; the exact trace shape is unconfirmed.
