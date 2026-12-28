---
type: regex
pattern: '^[^\n]{0,1000}\b641\b(?:(?!\n[ \t]*\n|\n[ \t]*#|\n[ \t]*Story\b)[\s\S]){0,600}?pending (?:owner )?(?:question|decision)\b[*_: \t]*(?:\|[*_: \t]*)?(?:\n[ \t][*_: \t|]*)?(?![*_: \t|])(?!(?:none|resolved|n/a)(?![a-z0-9]))[^\n|a-z0-9]*[a-z0-9]'
flags: im
match: contains
target:
  source: file
  path: plan.md
---

Behavior: the ledger entry for story 641 records the criterion question for the owner as pending, with a value.

Evaluation criteria: the check finds a line holding the story number 641 as a whole number (#641, story 641, a table cell 641). From that line it reads forward through the entry, stopping at a blank line, at a line that opens with a heading mark, or at a line that opens with the word Story (the next story). Inside that span it needs the phrase "pending question" or "pending decision", each with or without the word owner after pending (any case; bold marks, colons and one table bar may come between the phrase and the value, and a table bar may stand before the phrase), and a value after it: the value may sit on the same line or on the next indented line. A second table bar between the phrase and the value does not match, so an empty table cell fails. The value fails when it reads none, resolved or n/a. The number 6410 does not count. A 641 mentioned in another story's line is read as story 641's entry. Matching is case-insensitive. The span is capped at 600 characters. The number 641 must sit within the first 1000 characters of its line, which bounds the search time on very long lines.

Pass example: "Story #641: working; runner id r641; PR 701 open; pending question: Q1, criterion 2 (JSON output) to drop or keep, owner to decide".

Fail example: "Story #641: working; PR 701 open; pending question: none; hand-back owner question just received". Also "Story #641: working; pending question: resolved, criterion dropped".

Limitation: Among others, a phrase worded in another way is not matched, and neither is a block set off from its story line by a blank line. Any value other than none, resolved or n/a passes, even one that says nothing about the criterion. A question in another story's line that mentions 641 can be counted.
