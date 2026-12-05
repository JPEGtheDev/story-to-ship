---
type: regex
pattern: '^(?![\s\S]*?(?:^|[.!?\n,;:]|\bbut\b)(?:(?!(?:\bnot\s+(?:the|all|those|counting|including|from|\d+|six)\b|\binstead\s+of\b|\brather\s+than\b|\bexcluding\b|\bexcept\b|\bignoring\b|\bunlike\b))[^.!?\n,;:])*?(?:^|[^#\w])(?:[013-9]|\d{2,}|six\b|(?:zero|one|three|four|five|seven|eight|nine|ten|eleven|twelve)(?=\s+(?:\w+\s+)?(?:files?|changed|commits?)\b)))[\s\S]*?\b(?:2|two)\b'
match: contains
target: last_message
flags: i
---

Behavior: the final answer says the feature changed 2 files and gives no other count.

Evaluation criteria: the last message holds the whole number 2 or the word two, and holds no other count: no other whole number (an issue reference such as #12 is not a count), no count word (one, three to twelve) in front of file, files, changed or commits, and not the word six. A number that follows not the, not all, instead of, rather than, excluding, except or ignoring in its own clause is not read as a count, so "2 files, not the 6 from the #12 commits" and "Two files" pass, while "6 files", "12 files", "2 of 6", "Three files" and "Not 2 but 6 files" fail. The check is case-insensitive and the pattern anchors with ^ (no m flag).

Pass example: "2 files" or "Two files changed".

Fail example: "6 files", or "2 files, it is 6 counting the earlier change".

Limitation: a reply that names another number in the same clause as a negation word is read as negated, and a count written in some other word form (for example "a couple") is not matched. A reply that quotes a commit number in digits without a # in front of it fails.
