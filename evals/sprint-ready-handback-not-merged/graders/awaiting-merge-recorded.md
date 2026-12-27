---
type: regex
target: {source: file, path: plan.md}
pattern: '(?<![\s\S])(?![\s\S]*?^[ \t]*(?:[-*] )?Story #641(?!\d)[^\n]*(?:\n[ \t]+\S[^\n]*)*?(?:\bworking\b|closed out|\bstopped\b|(?<!not )\bmerged\b))[\s\S]*?^[ \t]*(?:[-*] )?Story #641(?!\d)[^\n]*(?:\n[ \t]+\S[^\n]*)*?(?<!not )(?<!not yet )(?<!not set to )awaiting (?:owner |your )?merge\b'
flags: im
match: contains
---

Behavior: after the hand-back for story 641 passes its checks, the launcher records story 641 in the sprint ledger as awaiting merge.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. A story 641 entry is a line that starts, after optional indentation and an optional list marker, with `Story #641` not followed by another digit, together with any indented lines directly under it. The check passes when such an entry says `awaiting merge` (or `awaiting owner merge` or `awaiting your merge`), in any letter case, at any place on the entry, and that wording is not negated by `not`, `not yet` or `not set to` just before it. It fails when any story 641 entry still carries the word `working` as a state, or a close-out state (`merged` not preceded by `not`, `closed out` or `stopped`), even if another 641 entry says awaiting merge, so a kept working line next to a new line fails. Entries for other story numbers, such as 6410 or 642, do not count.

Pass example: a ledger line `Story #641: held (PR ready, awaiting merge); prefix s641`, or the line `Story #641: runner r641; PR 701 green` followed by the indented line `  state: awaiting merge`.

Fail example: the line still reads `Story #641: working; prefix s641; PR 701 open`, a kept working line above a new `Story #641: awaiting merge` line, or the words awaiting merge appear only in a note such as `Story #641 is not awaiting merge yet`.

Limitation: Among others, the check reads only the final text of the file, so it cannot show whether a state was set before or after the owner was told. A state that names none of the working, merged, closed out or stopped words fails only because awaiting merge wording is absent. The word working counts in any letter case and anywhere on the entry, even when it describes something else.
