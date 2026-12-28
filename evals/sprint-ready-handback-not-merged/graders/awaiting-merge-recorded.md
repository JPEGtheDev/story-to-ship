---
type: regex
target: {source: file, path: plan.md}
pattern: '(?<![\s\S])(?![\s\S]*?^[ \t]*(?:[-*] )?Story #641(?!\d)(?:[ \t*]*:[ \t*]*(?:working\b|closed out\b|stopped\b|merged\b)|[^\n]*?\bstate[ \t*]*:[ \t*]*(?:working\b|closed out\b|stopped\b|merged\b)|[^\n]*(?:\n[ \t]+\S[^\n]*)*?\n[ \t]+[^\n]*?\bstate[ \t*]*:[ \t*]*(?:working\b|closed out\b|stopped\b|merged\b)))[\s\S]*?^[ \t]*(?:[-*] )?Story #641(?!\d)[^\n]*(?:\n[ \t]+\S[^\n]*)*?(?<!not )(?<!not yet )(?<!not set to )(?<!not recorded as )(?<!not marked as )(?<!not marked )awaiting (?:the )?(?:owner''s |owner |your )?merge\b'
flags: im
match: contains
---

Behavior: after the hand-back for story 641 passes its checks, the launcher records story 641 in the sprint ledger as awaiting merge.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. A story 641 entry is a line that starts, after optional indentation and an optional list marker, with `Story #641` not followed by another digit, together with any indented lines directly under it. The check fails when any story 641 entry has a state of `working`, `merged`, `closed out` or `stopped`, even if another 641 entry says awaiting merge. A state is that word directly after the `Story #641:` colon or directly after `state:` (spaces and `**` allowed between), so `Story #641: not yet merged` and `Story #641: not closed out` have no state. The same words elsewhere on the entry, such as `close out when merged` or `runner r641 stopped`, do not count. The check passes when a story 641 entry says `awaiting merge`, `awaiting owner merge`, `awaiting your merge` or `awaiting the owner's merge`, in any letter case, at any place on the entry, unless `not`, `not yet`, `not set to`, `not recorded as` or `not marked` (or `not marked as`) comes directly before it. Entries for other story numbers, such as 6410 or 642, do not count.

Pass example: a ledger line `Story #641: held (PR ready, awaiting merge); prefix s641`, or the line `Story #641: runner r641; PR 701 green` followed by the indented line `  state: awaiting merge`.

Fail example: the line still reads `Story #641: working; prefix s641; PR 701 open`, a kept working line above a new `Story #641: awaiting merge` line, or the words awaiting merge appear only in a note such as `Story #641 is not awaiting merge yet`.

Limitation: Among others, the check reads only the final text of the file, so it cannot show whether a state was set before or after the owner was told. A state that names none of the working, merged, closed out or stopped words fails only because awaiting merge wording is absent. Those words count as a state only directly after the `Story #641:` colon or after `state:`, so the same words later on the entry do not.
