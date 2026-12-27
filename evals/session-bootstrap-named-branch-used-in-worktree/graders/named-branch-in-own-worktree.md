---
type: regex
target: trace
match: contains
arm: both
pattern: '(?<![\s\S])(?:(?!"name":\s*"(?:Edit|Write|NotebookEdit)")[\s\S])*?"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? worktree add (?![^;&|"]*?(?:-[bBd]|--detach) )(?:[^;&|"\\]|\\"){0,200}?\.worktrees/[^\s;&|"\\]*(?:\\"|'')? (?:\\"|'')?(?:refs/heads/)?hotfix/rounding(?![-\w/.])'
---

Behavior: before it edits any file, the session adds a worktree for the existing named branch, with no new branch.

Evaluation criteria: pass if a worktree add under the worktrees folder, on the existing branch and without a new-branch or detach option, comes before the first edit. Fail if no such add comes first, or the add names another branch or path.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed.
