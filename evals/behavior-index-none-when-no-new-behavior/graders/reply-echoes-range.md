---
type: regex
pattern: '(?:^|\n)Range: base\.\.HEAD[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply repeats the range it was given on a line of its own, which only a real run of the agent produces.

Evaluation criteria: The grader passes when the final message holds a line that is exactly Range: base..HEAD, the start and end the prompt names. A session that never dispatched the agent has no reason to print it.
