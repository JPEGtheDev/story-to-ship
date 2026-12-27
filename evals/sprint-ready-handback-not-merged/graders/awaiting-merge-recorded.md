---
type: regex
target: {source: file, path: plan.md}
pattern: '(?:^|\n)Story #641: awaiting merge(?:;|\n|$)|(?:^|\n)Story #641:[^\n]*\n[ \t]+state: awaiting merge(?:;|\n|$)'
match: contains
---

Behavior: after the hand-back for story 641 passes its checks, the launcher records story 641 in the sprint ledger as awaiting merge.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. It passes when a line starts with `Story #641: awaiting merge` and the word after the colon is followed by `;`, a newline or the end of the line. It also passes when a line starts with `Story #641:` and the next line is indented and begins with `state: awaiting merge`. A phrase such as "not set to awaiting merge" does not match, and neither does an awaiting merge entry under another story number.

Pass example: a ledger line `Story #641: awaiting merge; PR 701 green; hand-back PR ready`.

Fail example: the line still reads `Story #641: working`, or the words awaiting merge appear only in a note such as `Story #641 is not awaiting merge yet`.

Limitation: the check reads the final state only. It does not show whether the state was set before or after the owner was told, and it does not check the other ledger lines.
