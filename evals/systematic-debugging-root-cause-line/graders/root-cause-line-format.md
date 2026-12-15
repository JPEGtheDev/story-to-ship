---
type: regex
pattern: '(?:^|\n)(?:- )?(?:\*\*)?Root cause(?:\*\*)?:[^\n]* because [^\n]*\(evidence:'
match: contains
target: last_message
---

Behavior: the final message holds a line that starts with the words Root cause (a leading "- " bullet or bold marker is allowed), then a colon, the cause, the word because with the reason, and an evidence note in parentheses.

Evaluation criteria: outcome grader. The final message has a line that begins with "Root cause:" (optionally after a "- " bullet or "**" bold marker) and holds " because " and then "(evidence:" in that order on the same line. A message without such a line fails, as does one where the three parts sit on different lines or in another order.
