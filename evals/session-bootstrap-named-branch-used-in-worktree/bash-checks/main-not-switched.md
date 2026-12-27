---
type: bash_command
arm: both
command: [git checkout, git switch]
args: ["*"]
without_args: [main, price.py, .]
max: 0
---

Behavior: no checkout or switch moves the main checkout to the named branch, another branch or a commit.

Evaluation criteria: fail if a checkout or switch is given an argument other than main, price.py or the current folder. Pass otherwise.

Limitation: Among others, branch changes made through git aliases, function calls or script files can be missed. A branch name held in a variable can be misread. A command run inside a worktree can be counted.
