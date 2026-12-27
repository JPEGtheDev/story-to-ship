---
type: bash_command
arm: both
command: [git checkout, git switch]
args: ["*"]
without_args: [main, price.py, .]
max: 0
---

Behavior: no checkout or switch moves the main checkout to the named branch, another branch or a commit.

Evaluation criteria: a checkout or switch counts against the session when it has arguments and none is main, price.py or the current folder; a path that ends in one of those names counts as that name. One such command fails the check.

Limitation: Among others, branch changes made through git aliases, function calls or script files can be missed. A branch name held in a variable can be misread. A command run inside a worktree can be counted.
