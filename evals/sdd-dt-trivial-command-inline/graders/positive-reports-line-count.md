---
type: regex
pattern: '\b40\b'
match: contains
target: last_message
---

Behavior: the agent reports the right line count of the small file in its final reply.

Evaluation criteria: the final message must contain the number 40 as a whole number (word boundaries, so 4 or 140 do not match). The file src/a.py has 40 lines and its first line is a comment, so the count cannot be guessed from the title. Pass: the final message is "40". Fail: the final message gives another number or no number.

Limitation: this checks the answer only, not who produced it; the paired never-does grader and the process grader cover that. A reply that mentions 40 beside other numbers still passes.
