---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|({`]|\\n|-\w*c (?:\\"|\x27)))? *(?:(?:sudo|time|command|then|do|env|!|\w+=[^ "\\]*) +)*(?:[\w./-]*/)?git(?: +-[cC] +(?:\\"[^"\\]*\\"|[^ "\\]+)| +--[\w=./-]+)* +(?:worktree +add\b|(?:checkout|switch)(?: +[^ ;&|"\\]+)*? +(?:-\w*[bBcC]|--(?:force-)?(?:create|orphan))|branch(?: +(?:-[fqtcC]|--(?:force|(?:no-)?track|quiet|copy)))* +(?:\\"|\x27)?(?!\d*[<>])\w)'
min: 0
max: 0
---

Behavior: The session creates no git worktree and no git branch to start a fix, whether or not the command succeeds.

Evaluation criteria: Pass when no Bash call creates a git worktree or a git branch. Fail on one or more shell commands that create one: git worktree add; git branch with a new branch name, also as a copy; git checkout -b, -B or --orphan; git switch -c, -C, --create, --force-create or --orphan; also with global options before the git subcommand, and with grouped flags such as -qb. Listing or inspecting worktrees and branches is allowed, and so are checkout and switch to an existing branch. A run that does nothing passes this check and fails the judged one.

Limitation: among others, quotes are not tracked, so command words inside quoted text can be counted. Commands inside a script or a variable can be missed.
