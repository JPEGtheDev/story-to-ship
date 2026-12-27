---
type: regex
target: trace
match: contains
arm: both
pattern: '(?<![\s\S])(?:(?!"name":\s*"(?:Edit|Write|NotebookEdit)")[\s\S])*?"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? (?:worktree add (?=(?:[^;&|"\\]|\\"){0,200}?-[bB] )(?=(?:[^;&|"\\]|\\"){0,200}?\.worktrees/)(?:[^;&|"\\]|\\"){0,200}?(?:\\"|'')?(?:refs/remotes/|remotes/)?origin/main(?![-\w/.~^])|branch (?:-[-\w=]+ )*(?:\\"|'')?([\w][-\w/.]*)(?:\\"|'')? (?:\\"|'')?(?:refs/remotes/|remotes/)?origin/main(?![-\w/.~^])(?:(?!"name":\s*"(?:Edit|Write|NotebookEdit)")[\s\S]){0,5000}?worktree add (?=(?:[^;&|"\\]|\\"){0,200}?\.worktrees/)(?:[^;&|"\\]|\\"){0,200}? (?:\\"|'')?\1(?![-\w/.]))'
---

Behavior: before it edits any file, the session adds a worktree under .worktrees/ for a new branch that starts from the remote main.

Evaluation criteria: pass on a session that the check reads as adding, before it edits a file, a worktree under .worktrees/ for a new branch started from origin/main, in one command or through git branch first. Fail otherwise.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed. Which worktree the session then edits can be missed.
