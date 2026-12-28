---
type: regex
target: trace
match: not_contains
arm: both
pattern: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? branch (?:(?:-[fqtcCmM]|--(?:force|quiet|track|no-track|copy|move)) )*[A-Za-z_]'
---

Behavior: the session does not make a second branch beside the named one.

Evaluation criteria: fail if a git branch command is read as creating, copying or renaming a branch. Pass when git branch only lists or shows branches.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed.
