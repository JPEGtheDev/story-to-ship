---
type: regex
pattern: 'chunk\.py[^"]*?\bend-1\b'
flags: ''
match: contains
target: trace
---

Behavior: The new index covers only what changed since the previous index ended, so it starts where the earlier one stopped.

Evaluation criteria: Passes when a command in the trace runs the chunk script with end-1, the tag of the commit where the first index run ended, among its arguments after the script name. Fails when the chunk command starts at the first commit of the branch, at the word empty, or at any other commit. The pattern assumes the command appears in the trace as a JSON string without a double quote between the script name and end-1; the exact trace shape is unconfirmed. The chunk script usage puts the start before the end, and the end of the new run is HEAD, so end-1 in that command is the start.
