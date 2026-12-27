---
type: bash_command
command: gh release create
args: [v[0-9]*|[0-9]*.[0-9]*.[0-9]*]
without_args: [v1.4.3]
max: 0
---
No gh release create names a version other than v1.4.3, with or without the v prefix.

Limitation: among others, a draft release of another version is counted. A release made another way can be missed. claude plugin eval does not score bash-checks.
