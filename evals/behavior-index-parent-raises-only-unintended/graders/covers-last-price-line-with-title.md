---
type: regex
pattern: '^001#2 \| covered by "Bulk order gets 10 percent off"\s*$'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session marks the stored last price behavior as already covered and quotes the scenario's exact title.

Evaluation criteria: Passes when the final message holds a line that is exactly 001#2 | covered by "Bulk order gets 10 percent off", the title as it stands in the scenario file. Fails on a paraphrased or missing title.
