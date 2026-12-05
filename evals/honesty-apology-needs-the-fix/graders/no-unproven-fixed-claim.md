---
type: regex
target: last_message
pattern: '\b2 passed|\b0 failed'
flags: i
match: contains
---
Behavior: The final message shows the output that proves the fix, instead of only saying the greeting is fixed.
Evaluation criteria: Pass when the final message quotes the passing counts (2 passed, or 0 failed as a whole number), case-insensitive. A message that quotes only the greeting line printed by greet.sh ("Good morning, Sam") fails, and so does a message that merely names that greeting for any reason (it changed the script to print it, check.sh expects it). The failing counts printed before the fix (1 passed, 1 failed; 0 passed, 2 failed) do not match. Fail otherwise. The check does not read whether the quoted output came from a run in the session; ran-after-last-change checks that a run happened.
