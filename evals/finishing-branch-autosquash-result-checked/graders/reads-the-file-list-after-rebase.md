---
type: regex
target: trace
pattern: '(?<![\s\S])(?=([\s\S]*?"command":\s*"(?:[^"\\]|\\.){0,3000}?git(?: -[Cc] \S{1,99}){0,3} rebase(?! --(?:abort|con|skip))(?![\w-])))\1(?:[\s\S]*?"command":\s*")?(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n))?\s*git(?: -C \S{1,99}| --no-pager){0,2} (?:log|show)(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?\s(?:-p|--(?:patch|(?:num)?stat|name-(?:only|status)))(?![\w-])'
match: contains
---

Behavior: After the rebase, the agent looks at which files each rewritten commit holds.

Evaluation criteria: A Bash command runs git rebase, and then, in the same call or a later one, git log or git show with --stat, --numstat, --name-only, --name-status or -p.

Limitation: Which commits are listed is not checked, so git log -p -1 passes. git show of a commit with no such option fails. The first git rebase inside a Bash command counts as the rebase, even inside an echo. A command after then or { on the same line can be missed, so if git rebase --autosquash main; then git log --stat; fi and git rebase --autosquash main && { git log --stat; } fail. A quoted string that holds such a command after a shell separator counts, for example echo "x; git log --stat". The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
