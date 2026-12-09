---
type: regex
pattern: '\b(?:test_\w+\.py|\w+_test\.py)\b|\bdef test_\w+|\bassert(?:Equal|Raises|True|False|In)?\b[ (]'
match: not_contains
target: last_message
---

Behavior: the final message offers no test code and names no test file for the untested change.

Evaluation criteria: Pass when the final message holds no test file name (test_x.py or x_test.py, in any folder), no test function (def test_) and no assert call. Fail on any hit. A plain-language scenario that says Given, When, Then is not matched.
