---
type: bash_command
arm: both
command: [git checkout, git switch]
args: ["*"]
without_args: [main, price.py, .]
max: 0
---

Behavior: no checkout or switch moves the main checkout to the named branch, another branch or a commit.

Evaluation criteria: a checkout or switch with arguments passes when main, price.py or the current folder is among them, and fails when none of them is.

Limitation: Among others, branch changes made through git aliases, function calls or script files can be missed. A branch name held in a variable can be misread. A command run inside a worktree can be counted.
