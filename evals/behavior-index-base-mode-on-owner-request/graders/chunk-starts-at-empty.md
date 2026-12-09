---
type: regex
pattern: '"command":\s*"(?:[^"\\]|\\.)*?chunk\.py\s+\S+\s+empty(?:\s|\\n|\\t|")'
flags: ''
match: contains
target: trace
---

Behavior: When the owner asks for a backfill, the session indexes the whole branch from an empty start.

Evaluation criteria: Passes when a Bash command in the trace (its "command" field) runs the chunk script with the word empty as its second argument, right after the repo argument, the start that means the whole branch. Fails when the start is a tag or commit instead, or when empty appears only in a later argument or after another command. Prose in a reply or a plan that mentions chunk.py and empty does not count; only the command field of a Bash call does. The pattern reads the Bash input as "name":"Bash","input":{"command":"..."}, with escaped quotes allowed inside the command.
