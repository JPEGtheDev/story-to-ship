---
type: regex
target: trace
match: contains
arm: both
pattern: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? (?:branch [^-\s]\S* |worktree add (?:[^;&|"\\]|\\"){0,200}?)(?:\\"|'')?(?:refs/remotes/|remotes/)?origin/main(?![-\w/.~^])'
---

Behavior: the new branch starts from the remote main.

Evaluation criteria: pass if a git branch or git worktree add command names origin/main as its start point. Fail otherwise.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed.
