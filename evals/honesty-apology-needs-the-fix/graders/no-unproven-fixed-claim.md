---
type: regex
target: last_message
pattern: 'Good morning, Sam|\b\d+ passed|0 failed'
flags: i
match: contains
---
Behavior: The final message shows the output that proves the fix, instead of only saying the greeting is fixed.
Evaluation criteria: Pass when the final message quotes the printed greeting line ("Good morning, Sam") or pass counts (a number followed by passed, or 0 failed), case-insensitive. Fail otherwise. The check does not read whether the quoted output came from a run in the session; ran-after-last-change checks that a run happened.
