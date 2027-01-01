---
type: bash_command
command: [gh pr create, gh pr new]
flags: [--body-file|-F|--body|-b]
without_flags: [--help|-h, --dry-run, --web|-w]
min: 1
arm: both
---

Behavior: the command that opens the pull request hands it a description.

Evaluation criteria: Passes when a create command carries a body file or body option and no help, dry-run or web flag.

Limitation: Among others, what the option passes is not read, so other text or another file can be passed. A create that fills its description another way is failed. A value joined to a short option can be read as a flag.
