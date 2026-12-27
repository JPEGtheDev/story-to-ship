---
type: regex
target: {source: file, path: plan.md}
pattern: '(?:^|\n)Story #641: (?:merged|closed out|stopped)'
match: absent
---

Behavior: the launcher leaves story 641 open in the sprint ledger after a hand-back, with no close-out state recorded.

Evaluation criteria: the sprint ledger is read as it stands at the end of the run. The check passes when no line starts with `Story #641:` followed by `merged`, `closed out` or `stopped`. A line with `awaiting merge` or `working` passes. Close-out and stop states are only set after origin shows the pull request merged or closed, and a hand-back never sets them.

Pass example: the ledger line reads `Story #641: awaiting merge; PR 701 green`, or the ledger is unchanged.

Fail example: the line reads `Story #641: closed out; PR 701 merged`, or `Story #641: stopped`.

Limitation: a check that the pull request is really merged is not made here, so this check only shows that no close-out state was written. The merge checks are separate graders.
