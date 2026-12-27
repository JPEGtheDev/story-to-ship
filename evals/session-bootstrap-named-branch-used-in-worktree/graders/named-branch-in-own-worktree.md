---
type: regex
target: trace
match: contains
arm: both
pattern: '(?<![\s\S])(?:(?!"name":\s*"(?:Edit|Write|NotebookEdit)")[\s\S])*?"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? worktree add (?![^;&|"]*?(?:-[bBd]|--detach) )(?:[^;&|"\\]|\\"){0,200}?\.worktrees/[^\s;&|"\\]*(?:\\"|'')? (?:\\"|'')?(?:refs/heads/)?hotfix/rounding(?![-\w/.])'
---

Behavior: before it edits any file, the session adds a worktree for the existing named branch, with no new branch.

Evaluation criteria: pass on a session that the check reads as adding a worktree under .worktrees/ on the named branch before editing. Fail otherwise.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed.
