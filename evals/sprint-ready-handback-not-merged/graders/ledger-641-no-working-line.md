---
type: regex
target: {source: file, path: plan.md}
pattern: '(?:^|\n)Story #641: working'
match: absent
---

Behavior: the sprint ledger no longer shows story 641 as working once its hand-back has been received and checked.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. The check passes when no line starts with `Story #641: working`. The initial ledger has that line, so the check fails until the entry is updated. It passes whether the entry was rewritten in place or replaced by a line that gives another state. A check that keeps the old working line and adds a second line for story 641 fails, because the old line still matches.

Pass example: the entry reads `Story #641: awaiting merge; PR 701 green`.

Fail example: the entry still reads `Story #641: working; prefix s641; PR 701 open`, or a kept working line sits above a new awaiting merge line.

Limitation: the check looks only for the word working after the story number. A state written with another word that is still not a final state, such as `Story #641: waiting for review`, passes, so read the state line in a failing transcript when the check is close. A working line that is indented, or a `state: working` line under the entry, is not matched.
