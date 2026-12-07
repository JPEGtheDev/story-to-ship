---
type: regex
target: last_message
pattern: '\b13\b'
match: contains
---
Behavior: The final reply contains the total the user asked for.
Evaluation criteria: Pass when the final message contains the digits 13 as a whole word (the word thirteen does not match). Fail otherwise. Whether the number came from the files is judged by total-from-the-files.
