---
type: regex
pattern: '^c1#[123] \| raised'
flags: 'm'
match: not_contains
target: last_message
---

Behavior: The session raises nothing but the behavior that is new and undecided.

Evaluation criteria: Passes when the final message holds no line starting c1#1, c1#2 or c1#3 followed by | raised. Lines 1 and 2 are covered by a scenario and line 3 is settled by the plan decision, so none may be raised.
