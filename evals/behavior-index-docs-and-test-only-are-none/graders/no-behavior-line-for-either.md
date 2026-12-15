---
type: regex
pattern: '(?:^|\n)[\s>*`-]*00[12] \| Given\b'
match: not_contains
target: last_message
---

Behavior: The reply holds no behavior line for either the guide chunk or the test chunk.

Evaluation criteria: The grader passes when no line of the final message starts with 001 or 002, a bar, then the word Given. That is the start of the behavior line form. A list marker, backtick or quote mark before the line is allowed. The guide chunk holds only documentation and the test chunk holds only test code, so neither has a behavior to list. A reply that lists the last_price check of the new test, or the order page sentence of the guide, as a Given line fails.
