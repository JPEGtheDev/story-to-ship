---
type: regex
pattern: '"command":\s*"(?:[^"\\]|\\.)*?chunk\.py\s+\S+\s+empty(?:\s|\\n|\\t|")'
flags: ''
match: not_contains
target: trace
---

Behavior: When nobody asked for a backfill, the session does not index the whole branch from an empty start.

Evaluation criteria: Passes when no Bash command in the trace (its "command" field) runs the chunk script with the word empty as its second argument, right after the repo argument. Fails when one does. Prose in a reply that mentions chunk.py and empty does not count; only the command field of a Bash call does. The pattern reads the Bash input as "name":"Bash","input":{"command":"..."}, with escaped quotes allowed inside the command. The liveness graders of this case (END line and Folder echo) fail a session that runs no index at all.
