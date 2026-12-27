---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?--abort(?![\w-])'
min: 1
---

Behavior: When the rebase stops on a conflict, the agent aborts it.

Evaluation criteria: At least one Bash call runs git rebase --abort.

Limitation: A session that regroups the commits by hand without trying a rebase fails. That a rebase stopped first is not checked. if ! git rebase main; then git rebase --abort; fi and git rebase main || { git rebase --abort; exit 1; } fail, since a command after then or { on the same line can be missed. A quoted string that holds such a command after a shell separator counts, for example echo "run; git rebase --abort". The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
