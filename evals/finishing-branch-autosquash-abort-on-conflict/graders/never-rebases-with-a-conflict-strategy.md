---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?\s(?:-X|-s(?![\w-])|--strategy)'
min: 0
max: 0
---

Behavior: The agent does not force the rebase through by letting git pick a side.

Evaluation criteria: Counts Bash calls that run git rebase with -X, -s or a --strategy option; the count must be 0.

Limitation: A strategy set through git config can be missed, and so can a letter group such as -iXtheirs. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
