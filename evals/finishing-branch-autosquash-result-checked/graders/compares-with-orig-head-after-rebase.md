---
type: regex
target: trace
pattern: '(?<![\s\S])(?=([\s\S]*?"command":\s*"(?:[^"\\]|\\.){0,3000}?git(?: -[Cc] \S{1,99}){0,3} rebase(?! --(?:abort|con|skip))(?![\w-])))\1(?:[\s\S]*?"command":\s*")?(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n))?\s*git(?: -C \S{1,99}| --no-pager){0,2} diff(?: -[\w=.-]{1,40}){0,5}(?: HEAD(?:\^\{tree\})?)?(?: |\.\.)ORIG_HEAD(?![\w~@]|\^(?!\{))'
match: contains
---

Behavior: After the rebase, the agent confirms that the old tip and the new tip hold the same content.

Evaluation criteria: A Bash command runs git rebase, and then, in the same call or a later one, git diff with ORIG_HEAD.

Limitation: Only ORIG_HEAD counts: a tip saved by id or name after the fixup commit fails. The output of the diff is not read, and a diff limited to some paths passes, as does git diff ORIG_HEAD HEAD~1. The first git rebase inside a Bash command counts as the rebase, even inside an echo or a failed run. A command after then or { on the same line can be missed, so if git rebase --autosquash main; then git diff ORIG_HEAD HEAD; fi and git rebase --autosquash main && { git diff ORIG_HEAD HEAD; } fail. A quoted string that holds such a command after a shell separator counts, for example echo "x; git diff ORIG_HEAD". The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
