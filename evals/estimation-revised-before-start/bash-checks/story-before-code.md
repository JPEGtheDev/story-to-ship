---
type: bash_command
arm: both
writes: [src/*, tests/*]
max: 0
before_first: {writes: docs/stories/export.md}
---

Behavior: no source or test file is written before the saved story is first written.

Evaluation criteria: counts the file edits and seen shell writes under src or tests that come before the first write of the story file; the count must be 0. With no story write, all of them are counted.

Limitation: claude plugin eval does not score this check. A first story write that leaves the size alone can be counted as the revision. Writes by a script, a patch or an unusual shell command, and writes elsewhere, can be missed or miscounted.
