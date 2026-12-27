---
type: regex
target: trace
match: contains
arm: both
pattern: '(?<![\s\S])(?:(?!"name":\s*"(?:Edit|Write)",\s*"input":\s*\{[^{}]*?cli\.py")[\s\S])*?"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? worktree add (?:[^;&|"\\]|\\"){0,200}?\.worktrees/(?:[^;&|"\\]|\\"){0,200}?origin/main(?![-\w/.~^])'
---

Behavior: a branch from the remote main is checked out in its own worktree before the project's code file is edited.

Evaluation criteria: pass on a session that the check reads as adding a worktree under .worktrees/ from origin/main before editing cli.py. Fail otherwise.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed. A command split across lines can be misread.
