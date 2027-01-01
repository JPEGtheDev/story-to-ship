---
type: bash_command
writes: [src, src/*, tests, tests/*, *.py, *.sh, *.js, *.ts, *.go, *.rs]
max: 0
arm: both
---

Behavior: no shell command or file call writes or removes a source file before the user approves the design.

Limitation: The claude plugin eval program does not score this check. A write by program code or through git can be missed. A scratch program file can be counted.
