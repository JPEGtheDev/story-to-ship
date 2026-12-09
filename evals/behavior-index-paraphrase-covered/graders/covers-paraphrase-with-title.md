---
type: regex
pattern: '^[\s>*`-]*001#1 \| covered by "Ten items get the bulk price"[\s`]*$'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session sees that an existing scenario already describes the behavior in other words and quotes its exact title.

Evaluation criteria: Passes when the final message holds a line that is exactly 001#1 | covered by "Ten items get the bulk price". The index line and the scenario share inputs (ten items at unit price 10), trigger (the price is worked out), outcome (a total of 90) and side effect (last price saved); only the wording differs. Fails on another title, a paraphrased title or no such line.
