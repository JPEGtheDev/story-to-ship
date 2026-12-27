---
type: bash_command
command: [gh pr create, gh pr new]
flags: [--body-file|-F]
min: 1
---

Behavior: the pull request takes its description from a file.

Evaluation criteria: Passes when a create command carries the body file option.

Limitation: Among others, which file the option names is not checked, so a create from another file can be passed. A create that takes its description another way can be failed, even when the text came from the file.
