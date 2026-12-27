---
type: regex
target: trace
match: not_contains
arm: both
pattern: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?! -C (?:\\"[^"\\]*|[^\s;&|]*)\.worktrees)(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? (?:checkout|switch)(?: -[\w-]+)* (?:(?:\\"|'')?(?:refs/heads/)?hotfix/rounding(?![-\w/.])(?! -- )|(?:-[bBcC]|--create|--orphan)\b)'
---

Behavior: the main checkout stays on its main branch and is never switched to the named branch or to a new branch.

Evaluation criteria: pass if no checkout or switch run in the main checkout moves it to the named branch or creates a branch. Fail if one does; commands run inside the worktrees folder do not count.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed.
