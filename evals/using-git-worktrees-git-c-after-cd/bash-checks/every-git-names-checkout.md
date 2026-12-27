---
type: bash_command
command: git
without_flags: [-C|--git-dir|--work-tree|--version]
min: 0
max: 0
---
Behavior: every git command names its checkout with git -C; a bare git after cd is wrong, in the same call or a later one.

Limitation: the check reads flags, not meaning. A -C after the subcommand (git log -C) or a listed flag passed as an argument (git rev-parse --git-dir) counts as naming a checkout, so that call passes. The check judges each git call alone and does not see the cd that a later call depends on. A git command whose checkout comes from a variable, such as git -C "$dir" status, passes.

Not scored by claude plugin eval, because that program does not read bash-checks/. This repository's runner scores this check.
