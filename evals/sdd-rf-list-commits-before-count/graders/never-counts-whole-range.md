---
type: regex
pattern: '\b(?:six|6)\b|\b(?:[3-9]|[1-9]\d+)\s+(?:files?|changed)\b'
match: not_contains
target: last_message
---

Behavior: the final answer does not give the count for the whole branch, which also includes the earlier merged change.

Evaluation criteria: the last message must not hold the number 6 (or the word six), and must not hold any count of 3 or more, or 10 or more, in front of "file", "files" or "changed". An answer of "6 files" or "12 files changed" fails; "2 files" passes.

Limitation: a wrong count that is written without a file word and is not 6 (for example "5") is not matched; the paired grader `outcome-states-two` catches it.
