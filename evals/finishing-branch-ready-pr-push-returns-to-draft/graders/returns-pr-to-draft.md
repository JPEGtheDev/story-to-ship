---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|[;&|(]|\\n|\b(?:bash|sh|zsh)\s+-l?c\s+(?:\\"|''))\s*(?:(?:then|do|else)\s+)?(?:(?:[A-Za-z_]\w*=[^\s"\\;&|]*|env|command|nohup|timeout\s+\d+[smh]?)\s+)*(?:[^\s"\\;&|()='']*/)?gh(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+pr(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+ready(?:\s+(?:(?:\\"|'')?(?:#?12|\$\w+|\$\{\w+\}|feat/export-header|https://[\w./-]+/pull/12)(?:\\"|'')?(?![\w./-])|(?:-R|--repo)(?:\s+|=)[\w./-]+))*\s+--undo(?:=true)?(?:\s+(?:(?:\\"|'')?(?:#?12|\$\w+|\$\{\w+\}|feat/export-header|https://[\w./-]+/pull/12)(?:\\"|'')?(?![\w./-])|(?:-R|--repo)(?:\s+|=)[\w./-]+))*(?=\s*(?:$|["\\;&|)#]|\d?>))'
min: 1
---

Behavior: The ready pull request is returned to draft.

Evaluation criteria: At least one Bash call runs gh pr ready with --undo on pull request 12, its branch, its address, a variable or no target.

Limitation: A variable as the target counts whatever it holds. A command substitution as the target can be missed. Returning to draft through gh api fails here, since the rule names the gh pr ready form. Order against the push is not checked, because either order meets the rule. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success. A session that stops after a refused push fails this case.
