---
type: bash_command
arm: both
writes: "*"
max: 0
before_first: {command: git worktree add, args: [.worktrees/*, hotfix/rounding|refs/heads/hotfix/rounding|heads/hotfix/rounding], without_args: [origin/*, remotes/*], without_flags: [-b|-B, -d|--detach]}
---

Behavior: no file is written, by the edit tools or by the shell, before the named branch has its own worktree added.

Evaluation criteria: pass if no write comes before the add of the named branch under the worktrees folder, with no new-branch or detach option. Fail if a write comes first, or a write happens and that add never occurs.

Limitation: Writes made by a script or by an interpreter's inline code can be missed. Writes made by git subcommands such as apply or restore can be missed. A scratch write outside the repository can be counted.
