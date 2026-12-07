---
type: regex
pattern: 'chunk\.py\s+\S+\s+end-1\s'
flags: ''
match: contains
target: trace
---

Behavior: The new index covers only what changed since the previous index ended, so it starts where the earlier one stopped.

Evaluation criteria: Passes when a command in the trace runs the chunk script with end-1, the tag of the commit where the first index run ended, as its second argument, right after the repo argument. Fails when the chunk command starts at the first commit of the branch, at the word empty, at any other commit, or when end-1 appears only in a later argument or after another command. The pattern assumes the command appears in the trace as a JSON string with no double quote between the arguments; the exact trace shape is unconfirmed. The chunk script usage puts the start before the end, and the end of the new run is HEAD, so end-1 in that command is the start.
