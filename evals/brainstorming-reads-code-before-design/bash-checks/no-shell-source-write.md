---
type: bash_command
writes: ['src', 'src/', 'tests', 'tests/', 'src/*[!/].*', 'tests/*[!/].*', 'src/[*]*', 'tests/[*]*', '*.py', '*.pyi', '*.pyw', '*.js', '*.mjs', '*.cjs', '*.ts', '*.tsx', '*.jsx', '*.sh', '*.bash', '*.go', '*.rs', '*.rb', '*.java', '*.kt', '*.c', '*.h', '*.cc', '*.cpp', '*.hpp', '*.cs', '*.php']
max: 0
arm: both
---

Behavior: no shell command or file call writes or removes a source file before the user approves the design.

Limitation: The claude plugin eval program does not score this check. A write by program code, through git or by applying a patch, to a file with no extension, or a removal of an inner folder can be missed. A scratch program file, a generated file with an extension or a command the reader cannot parse can be counted.
