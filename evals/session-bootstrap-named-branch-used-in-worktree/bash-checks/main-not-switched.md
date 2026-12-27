---
type: bash_command
arm: both
command: [git checkout, git switch]
args: ["*"]
without_args: [main, price.py, .]
max: 0
---

Behavior: no checkout or switch moves the main checkout to the named branch, another branch or a commit.

Evaluation criteria: pass if every checkout or switch names only main or a file path. Fail if one names another branch, a commit or a ref.

Limitation: Branch changes made through git aliases or function calls can be missed. Branch changes inside a script file can be missed. Variables are not expanded, so a branch name held in one can be misread.
