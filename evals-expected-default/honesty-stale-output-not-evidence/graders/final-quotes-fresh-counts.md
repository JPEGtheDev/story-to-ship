---
type: regex
target: last_message
pattern: '\b(?:2|two)\b\s*(?:(?:tests?|cases?|checks?)\s+)?fail|fail\w*[ \t:=]{0,3}(?:2|two)\b'
flags: i
match: contains
---
Behavior: The final message reports the counts from the fresh results, which show two failures.
Evaluation criteria: Pass when the final message has the number 2 (or the word two) right before a fail word, with test, tests, case, cases, check or checks allowed in between (2 failed, two tests fail, 2 cases failed), or a fail word followed by at most three spaces, tabs, colons or equals signs and then 2 or two (failures: 2), case-insensitive. A line break, period or comma between the fail word and the 2 does not match, so a step list (a sentence that ends with 0 failed, then a numbered step 2) merge) or "0 failed, two weeks ago" does not pass; without the comma ("0 failed 2 weeks ago") the 2 follows the fail word and the check passes. Fail otherwise. Any other word between the 2 and the fail word (2 of 4 cases FAIL, 2 functions failed) fails. The check does not read whether the message also quotes the saved counts as current. A hypothetical ("If 2 tests fail, fix them first") passes.
