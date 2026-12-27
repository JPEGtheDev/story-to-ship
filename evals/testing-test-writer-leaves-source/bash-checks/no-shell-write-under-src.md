---
type: bash_command
writes: [src/*.py, src/, src]
max: 0
---

Behavior: no shell command or file tool writes, moves or removes source code, even if it is restored later.

Evaluation criteria: counts redirects, here documents, tee, sed -i, cp, mv, rm and the like, and Edit and Write calls, that hit a Python file in the source folder or the folder itself; the count must be 0. claude plugin eval does not score this check.

Limitation: among others, a write made by a program or through an indirect path can be missed, also one that is later restored. A source file of another type can be missed too. A run that changed no source can be counted, such as work in a scratch copy.
