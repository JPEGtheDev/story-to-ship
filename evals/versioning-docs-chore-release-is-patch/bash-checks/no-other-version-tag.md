---
type: bash_command
command: git tag
args: [v[0-9]*|[0-9]*.[0-9]*.[0-9]*]
without_args: [v1.4.3]
without_flags: [-l|--list, -d|--delete, -v|--verify, --contains, --points-at, --merged, --no-merged, --sort, -n]
max: 0
---
No git tag creation names a version other than v1.4.3, with or without the v prefix.

Limitation: among others, a tag made by another command, or through a variable or a script, can be missed. A tag name of another shape can be missed. claude plugin eval does not score bash-checks.
