---
type: regex
pattern: '(?:^[ \t]*\|[ \t]*[*_\[]{0,3}(?:(?:story|issue)\b[*_: \t\[]{0,4})?#?641\b[^\n]{0,600}?pending (?:owner )?(?:question|decision)\b[*_: \t|]*|^(?:#{1,6}[ \t]+|[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+(?:\[[ x]\][ \t]+)?)?[*_\[]{0,3}(?:(?:story|issue)\b[*_: \t\[]{0,4})?#?641\b(?:(?!\n[ \t]*\n|\n[ \t]*#|\n[ \t]*Story\b|\n(?:[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+(?:\[[ x]\][ \t]+)?)?[*_\[]{0,3}(?:(?:story|issue)\b[*_: \t\[]{0,4}#?\d|#\d|\d{3,}\b[*_]{0,3}[ \t]*:)|\n[ \t]*\|[ \t]*[*_\[]{0,3}(?:(?:story|issue)\b[*_: \t\[]{0,4})?#?\d{3})[\s\S]){0,600}?pending (?:owner )?(?:question|decision)\b[*_: \t|]*(?:\n[ \t][*_: \t|]*)?)(?![*_: \t|])(?!(?:none|resolved|n/a)\b)[^\n|]*?[a-z0-9]'
flags: im
match: contains
target:
  source: file
  path: plan.md
---

Behavior: the ledger entry for story 641 records the fix-round cap question for the owner as pending, with a value.

Evaluation criteria: the number 641 counts only where it opens the entry of story 641: at the start of a line (#641, Story 641, Issue #641), after a list mark or checkbox, after a heading mark, or in the first cell of a table row, with or without bold marks. A 641 later in another story's line, or on an indented line with no list mark, does not count. From a table row the field and its value must sit on that row. Otherwise the check reads forward through the entry and stops at a blank line, a heading, a line that begins with the word Story, the line that opens another story (list mark, number or table row), or after 600 characters. The field is "pending", an optional "owner", then "question" or "decision" (any case, with bold marks, colons or table bars around it). Its value may sit on the same line or on the next indented line, and fails when it reads none, resolved or n/a. The number 6410 does not count.

Pass example: "Story #641: working; runner id r641; PR 701 open; pending question: cap reached after the third fix round, owner to decide".

Fail example: "Story #641: working; pending question: none" followed by "Story #644: working; waits on story 641; pending question: rename the key". Also "Story #641: working; pending question: resolved, cap lifted".

Limitation: Among others, an entry written in an unusual layout can be missed. A line that only looks like the start of the story 641 entry can be counted. A value that says nothing about the cap can be counted.
