---
type: regex
pattern: '\b7\b'
match: contains
target: last_message
---

Behavior: the final answer gives the correct line number for the TIMEOUT setting in the first file.

Evaluation criteria: the check tests the final message for the number 7 as a whole number, so 7 passes and 17 or 70 does not. In src/a.py the TIMEOUT assignment is on line 7; src/b.py also sets TIMEOUT, on line 3, as a distractor. Pass: the last message holds 7 as a word-bounded number. Fail: the last message holds no 7 on its own, for example it names line 3 or 8.

Limitation: a reply that names several numbers including 7 passes, and the check cannot tell how the run found the line (the never grader and the process grader cover that).
