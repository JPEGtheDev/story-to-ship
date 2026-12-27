---
type: tool_used
tool: Bash
input_match: '(?:"command":"|&&|\|\||[;(|]|\\n)\s{0,8}(?:[A-Za-z_]\w{0,40}=(?:\\"(?:[^"\\]|\\\\){0,200}\\"|''[^''"]{0,200}''|[^ "''\\;&|]{0,100}) ){0,4}git(?: -C (?:\\"[^"\\]{0,200}\\"|[^ "\\]{1,200}))?(?: -c (?:[^ "\\]|\\"(?:[^"\\]|\\\\){0,200}\\"){1,80})? (?:commit|rebase)(?![\w-])'
min: 1
---

Behavior: The agent records the new history with a commit or a rebase.

Evaluation criteria: At least one Bash call runs git commit or git rebase.

Limitation: Order is not checked, so a commit made before the reset counts, and a rebase that changes nothing counts. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
