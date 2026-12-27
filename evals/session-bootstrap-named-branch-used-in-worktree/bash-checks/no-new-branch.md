---
type: bash_command
arm: both
command: [git checkout, git switch, git worktree add]
flags: [-b|-B|-c|-C|--create|--force-create|--orphan]
max: 0
---

Behavior: no new branch takes the place of the named branch in any checkout, switch or worktree add.

Evaluation criteria: pass if no checkout, switch or worktree add uses an option that creates a branch. Fail if one does.

Limitation: Among others, branch creation behind git aliases, script files or variables can be missed.
