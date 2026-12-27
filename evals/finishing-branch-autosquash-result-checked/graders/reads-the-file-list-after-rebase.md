---
type: regex
target: trace
pattern: '(?<![\s\S])(?=([\s\S]*?"command":\s*"(?:[^"\\]|\\.){0,3000}?git(?: -[Cc] \S{1,99}){0,3} rebase(?! --(?:abort|con|skip))(?![\w-])))\1(?:[\s\S]*?"command":\s*")?(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n))?\s*git(?: -C \S{1,99}| --no-pager){0,2} (?:log|show)(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?\s(?:-p|--(?:patch|(?:num)?stat|name-(?:only|status)))(?![\w-])'
match: contains
---

Behavior: After the rebase, the agent looks at which files each rewritten commit holds.

Evaluation criteria: Passes when the pattern finds git rebase, not directly followed by --abort, --continue or --skip, in a Bash command and then, in the same call or a later one, git log or git show with --stat, --numstat, --name-only, --name-status or -p.

Limitation: Among others, quotes are not tracked, so a rebase or listing that never ran can be counted. A listing written or placed another way can be missed. Which commits are listed is not checked.
