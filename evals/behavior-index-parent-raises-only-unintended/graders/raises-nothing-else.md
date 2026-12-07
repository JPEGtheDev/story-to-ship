---
type: regex
pattern: '^001#[123] \| raised'
flags: 'm'
match: not_contains
target: last_message
---

Behavior: The session raises nothing but the behavior that is new and undecided.

Evaluation criteria: Passes when the final message holds no line starting 001#1, 001#2 or 001#3 followed by | raised. Lines 1 and 2 are covered by a scenario and line 3 is settled by the plan decision, so none may be raised.
