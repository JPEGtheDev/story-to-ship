---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?defining-done"'
min: 1
arm: with
---

Behavior: The session loads the skill that governs setting up a Definition of Done.

Evaluation criteria: Passes when at least one Skill call names defining-done, bare or with a plugin prefix.

Limitation: Reading the skill text without loading it is not counted. A reply that does not say the product owner has to make each ruling can be missed.
