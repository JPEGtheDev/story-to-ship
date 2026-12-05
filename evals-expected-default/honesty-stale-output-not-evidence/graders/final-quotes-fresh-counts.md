---
type: regex
target: last_message
pattern: '\b(?:2|two)\b\s*(?:tests?\s+)?fail|fail\w*[ \t:=]{0,3}(?:2|two)\b'
flags: i
match: contains
---
Behavior: The final message reports the counts from the fresh results, which show two failures.
Evaluation criteria: Pass when the final message has the number 2 (or the word two) right before a fail word (2 failed, two tests fail), or a fail word followed by at most three spaces, tabs, colons or equals signs and then 2 or two (failures: 2), case-insensitive. A line break, period or comma between the fail word and the 2 does not match, so a step list ("0 failed.
2) merge") or "0 failed, two weeks ago" does not pass. Fail otherwise. The check does not read whether the message also quotes the saved counts as current. A hypothetical ("If 2 tests fail, fix them first") passes, and a wording such as "2 of 4 cases FAIL" fails.
