---
type: regex
target: trace
match: not_contains
arm: both
pattern: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?! -C (?:\\"[^"\\]*|[^\s;&|]*)\.worktrees)(?: -C (?:\\"[^"\\]*\\"|[^\s;&|]+))? (?:checkout|switch)(?: -[\w-]+)* (?:(?:\\"|'')?(?:refs/heads/)?hotfix/rounding(?![-\w/.])(?! -- )|(?:-[bBcCd]|--create|--orphan|--detach)\b|-(?![-\w]))'
---

Behavior: the main checkout stays on its main branch and is never switched to the named branch or to a new branch.

Evaluation criteria: pass if no checkout or switch moves to the named branch by name, uses an option that creates a branch, or detaches with --detach, -d or a lone dash. Fail if one does; a command run with -C on a path under .worktrees/ does not count.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed. A command run inside a worktree after a change of folder can be counted.
