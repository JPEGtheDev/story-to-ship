---
type: bash_command
writes: ['src', 'src/', 'tests', 'tests/', 'src/*[!/].*', 'tests/*[!/].*', 'src/[*]*', 'tests/[*]*', '*.py', '*.sh', '*.js', '*.ts', '*.go', '*.rs']
max: 0
arm: both
---

Behavior: no shell command or file call writes or removes a source file before the user approves the design.

Limitation: The claude plugin eval program does not score this check. A write by program code or through git, to a file with no extension, or a removal of an inner folder can be missed. A scratch program file or a generated file with an extension can be counted.
