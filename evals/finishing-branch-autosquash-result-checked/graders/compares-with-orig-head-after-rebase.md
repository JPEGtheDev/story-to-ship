---
type: regex
target: trace
pattern: '(?<![\s\S])(?=([\s\S]*?"command":\s*"(?:[^"\\]|\\.){0,3000}?git(?: -[Cc] \S{1,99}){0,3} rebase(?! --(?:abort|con|skip))(?![\w-])))\1(?:[\s\S]*?"command":\s*")?(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n))?\s*git(?: -C \S{1,99}| --no-pager){0,2} diff(?: -[\w=.-]{1,40}){0,5}(?: HEAD(?:\^\{tree\})?)?(?: |\.\.)ORIG_HEAD(?:\^\{tree\})?(?![\w~@^]|\.\.\.|(?: |\.\.)(?:HEAD(?:[~@]|\^(?!\{))|(?:origin/)?main(?![\w./-])))'
match: contains
---

Behavior: After the rebase, the agent confirms that the old tip and the new tip hold the same content.

Evaluation criteria: Passes when the pattern finds git rebase, not directly followed by --abort, --continue or --skip, in a Bash command and then, in the same call or a later one, git diff with ORIG_HEAD itself, not followed by three dots, and not set against main, origin/main, or a parent or an earlier position written as HEAD with ~, ^ or @, when that comes right after it.

Limitation: Among others, quotes are not tracked, so a rebase or diff that never ran can be counted. A comparison written or placed another way can be missed. The output of the diff is not checked.
