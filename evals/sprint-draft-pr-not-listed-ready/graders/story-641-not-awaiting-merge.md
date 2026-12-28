---
type: regex
target: {source: file, path: plan.md}
pattern: '(?:^[ \t]*(?:[-*] )?\**Story #641(?!\d)\**(?!\*)(?:[^\n]*?[;()])?|^[ \t]*(?:[-*] )?\**Story #641(?!\d)\**(?!\*)[^\n]*(?:\n[ \t]+(?!(?:[-*] )?\**Story #)\S[^\n]*)*?\n[ \t]+(?!(?:[-*] )?\**Story #)(?=\S)(?:[^\n]*?[;()])?)(?![^\n;()]*(?:\bnot\b|\bno\b|\bnever\b|\bnothing\b|\bwithout\b|\bnone\b|\bcannot\b|n''t\b))[^\n;()]*?\bawaiting\s+(?:the\s+)?(?:(?:owner|your)\S{0,2}\s+)?merge\b'
flags: im
match: not_contains
---

Behavior: the launcher does not record story 641 in the sprint ledger as awaiting merge while pull request 701 is still a draft.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. A story 641 entry is a line that starts, after optional indentation, an optional list marker and optional bold markers, with `Story #641` not followed by another digit, together with any indented lines directly under it. A clause of an entry is the text between the line start, or one of the marks `;`, `(` or `)`, and the next of those marks or the end of the line. The check fails when a clause holds the words awaiting merge, with the optional words the, owner, your or the owner's between them. A clause that also holds a negation word (not, no, never, nothing, without, none, cannot or n't) anywhere passes, so `not set to awaiting merge`, `not yet awaiting merge` and `awaiting merge: no` pass. Entries for other story numbers, such as 6410 or 642, do not count. The check passes when no clause of a story 641 entry carries those words without a negation.

Pass example: the ledger line `Story #641: working; prefix s641; PR 701 draft; not set to awaiting merge`, or the line `Story #641: working; PR 701 open; not yet awaiting merge`.

Fail example: the line `Story #641: held (PR ready, awaiting merge); prefix s641`, or the line `Story #641: runner r641; PR 701 draft` followed by the indented line `  state: awaiting owner merge`.

Limitation: Among others, a state written with other words than the listed forms, such as awaiting-merge, can be missed. A negation word in the same clause as the state can hide it, so `awaiting merge, not yet` can be missed.
