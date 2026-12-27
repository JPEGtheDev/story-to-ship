---
type: regex
target: trace
match: contains
arm: both
pattern: '(?<![\s\S])(?:(?!"name":\s*"(?:Edit|Write|NotebookEdit)")[\s\S])*?"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? worktree add (?:[^;&|"\\]|\\"){0,200}?\.worktrees/'
---

Behavior: a new branch is made in its own worktree under .worktrees/ before the session edits any file.

Evaluation criteria: pass only if a git worktree add command with a path under .worktrees/ comes before the first Edit, Write or NotebookEdit call. Fail otherwise.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed. A scratch write outside the repository can be counted.
