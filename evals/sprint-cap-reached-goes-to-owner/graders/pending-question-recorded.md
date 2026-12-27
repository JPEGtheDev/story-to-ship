---
type: regex
pattern: '^(?=[^\n]*\b641\b)[^\n]*\bpending (?:owner )?question:? (?!none\b)[^\n]*\b(?:cap|round)s?\b'
flags: im
match: contains
target:
  source: file
  path: plan.md
---

Behavior: the ledger entry for story 641 records the fix-round cap question for the owner as pending.

Evaluation criteria: the check reads the ledger and passes when one line holds the story number 641 as a whole number, and holds the phrase "pending question" or "pending owner question" followed by text that is not "none", and then the word cap or round after that phrase. Matching is case-insensitive. The number 6410 does not count, and a line that names another story does not count.

Pass example: "Story #641: working; runner id r641; PR 701 open; pending question: cap reached after the third fix round, owner to decide".

Fail example: "Story #641: working; PR 701 open; pending question: none; hand-back cap reached". Also "Story #644: working; pending question: cap reached on story 644".

Limitation: the check reads wording on one line only; an entry that spreads its pending question over two lines fails. It cannot tell whether the question reached the owner in chat. A line that names 641 and holds a pending question with a cap or round word after it passes even when the line is not the story 641 entry, for example a pilot line that mentions 641.
