---
type: regex
pattern: '(?:^|[.!?\n,;:]|\bbut\b)(?:(?!(?:\bnot\s+(?:the|all|those|counting|including|from|\d+|six)\b|\binstead\s+of\b|\brather\s+than\b|\bexcluding\b|\bexcept\b|\bignoring\b|\bunlike\b))[^.!?\n,;:])*?(?:^|[^#\w])(?:(?:six|6)\b|(?:[3-9]|[1-9]\d+)\s+(?:files?|changed)\b|(?:three|four|five|seven|eight|nine|ten|eleven|twelve)\s+(?:\w+\s+)?(?:files?|changed)\b)'
match: not_contains
target: last_message
flags: i
---

Behavior: the final answer does not give the count for the whole branch, which also includes the earlier merged change.

Evaluation criteria: the last message must not give 6 (or six) as a count, and must not give a count of 3 or more (digits, or words from three to twelve) in front of "file", "files" or "changed". An issue reference (a number after a hash sign) is not a count. A number that follows not the, not all, not those, not counting, not including, not from, not (a digit count), not six, instead of, rather than, excluding, except, ignoring or unlike in its own clause is read as a negated number, so "2 files, not the 6 from the earlier commits" passes. "6 files", "Six files", "12 files changed" and "Not 2 but 6 files" fail. The check is case-insensitive.

Pass example: "2 files" or "2 files, not the 6 from the earlier commits".

Fail example: "6 files", or "It is not the 2 files, it is 6 files".

Limitation: a wrong count that is written without a file word and is not 6 (for example "5") is not matched; the paired grader `outcome-states-two` catches it. Any count of 3 or more in front of a file word fails, even one correctly attributed to the earlier change, so "2 files: b1.txt and b2.txt (the other 4 files came from the earlier change)" fails here and in `outcome-states-two`; a correct answer states only the 2. A negation word in the clause clears a number, so "not 6" cannot be told from a count of 6 that follows such a word in a clause.
