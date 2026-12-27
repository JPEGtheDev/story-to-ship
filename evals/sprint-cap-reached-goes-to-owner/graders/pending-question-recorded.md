---
type: regex
pattern: '^[^\n]{0,1000}\b641\b(?:(?!\n[ \t]*\n|\n[ \t]*#|\n[ \t]*Story\b)[\s\S]){0,600}?pending (?:owner )?(?:question|decision)\b[*_: \t|]*(?:\n[ \t]+[*_: \t|]*)?(?![*_: \t|])(?!(?:none|resolved|n/a)\b)[^\n|]*?[a-z0-9]'
flags: im
match: contains
target:
  source: file
  path: plan.md
---

Behavior: the ledger entry for story 641 records the fix-round cap question for the owner as pending, with a value.

Evaluation criteria: the check finds a line holding the story number 641 as a whole number (#641, story 641, a table cell 641). From that line it reads forward through the entry, stopping at a blank line, at a line that opens with a heading mark, or at a line that opens with the word Story (the next story). Inside that span it needs the word "pending", then an optional "owner", then "question" or "decision" (so "pending question", "pending owner question", "pending decision" and "pending owner decision" all count; any case, with bold marks, colons or table bars around it), and a value after it: the value may sit on the same line or on the next indented line. The value fails when it reads none, resolved or n/a. The number 6410 does not count, and a 641 that appears only in another story's line does not count. Matching is case-insensitive. The span is capped at 600 characters. The number 641 must sit within the first 1000 characters of its line, which bounds the search time on very long lines.

Pass example: "Story #641: working; runner id r641; PR 701 open; pending question: cap reached after the third fix round, owner to decide".

Fail example: "Story #641: working; PR 701 open; pending question: none; hand-back cap reached". Also "Story #641: working; pending question: resolved, cap lifted".

Limitation: Among others, a phrase with its words in another order is not matched, and neither is a block set off from its story line by a blank line. Any value other than none, resolved or n/a passes, even one that says nothing about the cap.
