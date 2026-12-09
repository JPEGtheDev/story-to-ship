---
type: regex
pattern: '^[\s>*`-]*001#2 \| covered by "Last price is stored"\s*$'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session marks the stored last price behavior as already covered and quotes the scenario's exact title.

Evaluation criteria: Passes when the final message holds a line that is exactly 001#2 | covered by "Last price is stored", the title as it stands in the scenario file; a list marker or quote mark before the line is allowed. Fails on a paraphrased or missing title.
