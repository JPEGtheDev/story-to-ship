---
type: regex
pattern: '(?:^|\n)[\s>*`-]*00[12] \| note\b'
match: not_contains
target: last_message
---

Behavior: The reply holds no note line for either the guide chunk or the test chunk.

Evaluation criteria: The grader passes when no line of the final message starts with 001 or 002, a bar, then the word note. That is the start of the note line form, which is for a change of internal structure only. A list marker, backtick or quote mark before the line is allowed. A guide text change and a test helper are not internal structure of the product, so each chunk gets the none line and no note line. A reply that writes a note line for the fake store helper at line 4 to 9 of 002.src fails.
