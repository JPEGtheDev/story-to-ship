---
type: bash_command
command: [gh pr create, gh pr new]
flags: [--body-file|-F]
min: 1
---

Behavior: the pull request takes its description from a file.

Evaluation criteria: Passes when a create command carries the body file option.

Limitation: Does not read which file the option names; a sibling check requires the file name anywhere in the same call, so a call that prints the file and then creates from another one passes every check once the file was edited. Text passed with the body option, even read from the file, fails.
