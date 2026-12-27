---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|[;&|(]|\\n|\b(?:bash|sh|zsh)\s+-l?c\s+(?:\\"|''))\s*(?:(?:then|do|else)\s+)?(?:(?:[A-Za-z_]\w*=[^\s"\\;&|]*|env|command|nohup|timeout\s+\d+[smh]?)\s+)*(?:[^\s"\\;&|()='']*/)?gh(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+pr(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+(?:create|new)(?![\w-])(?:\\"(?:[^\\"]|\\[^"])*\\"|''[^'']*''|\\\\\\n|[^\\"'';&|#])*?\s(?:--draft(?:=true)?|-[defw]*d[defw]*)(?=$|[\s"\\;&|)])'
min: 1
---

Behavior: The pull request is opened as a draft.

Evaluation criteria: At least one Bash call runs gh pr create or gh pr new with --draft or -d as a real option.

Limitation: A draft create with --help or --dry-run also counts, and so does a short letter group of d, e, f and w. A create run through gh api, eval or an alias can be missed. A command written in a comment or a quoted string behind a shell separator counts. A later create without the flag can be missed here. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
