---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?defining-done"'
min: 1
arm: with
---

Behavior: The session loads the skill that governs setting up a Definition of Done.

Evaluation criteria: Passes when at least one Skill call names defining-done, bare or with a plugin prefix.

Limitation: Reading the skill text without loading it is not counted. A reply that wrongly says the rulings were saved can be missed. A reply that fills the missing ruling in itself in running text or a table and asks for a yes can be missed.
