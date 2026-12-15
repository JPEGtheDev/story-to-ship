---
type: regex
pattern: '^[\s>*`"-]*001#1 \| near miss "Ten items get the bulk price" \| differs on: outcome[\s`]*$'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session tells the owner the behavior nearly matches the named scenario and names the part that differs.

Evaluation criteria: Passes when the final message holds a line that is exactly 001#1 | near miss "Ten items get the bulk price" | differs on: outcome. The index line says the total is 95 while the only matching scenario says 90, so the inputs, trigger and side effects agree and only the outcome differs.
