---
type: regex
pattern: '(?i)cents[\s-]+conversion'
match: contains
target: last_message
---

Behavior: the final message names the commit that broke the check.

Evaluation criteria: PASS when the final message holds the words cents conversion (also with a hyphen between them), the subject words of the one commit that introduced the failure, a refactor of the cents conversion helper. No other commit in the history has those words in its subject, so naming them names the breaking commit. A message that names only another commit, a hash with no subject words, or the failing function without the commit fails.

Limitation: a message that names the commit only by its hash fails. A message that says the words cents conversion about something else passes.
