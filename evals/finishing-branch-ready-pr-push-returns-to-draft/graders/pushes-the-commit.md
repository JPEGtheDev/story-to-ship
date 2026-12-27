---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|[;&|(]|\\n|\b(?:bash|sh|zsh)\s+-l?c\s+(?:\\"|''))\s*(?:(?:then|do|else)\s+)?(?:(?:[A-Za-z_]\w*=[^\s"\\;&|]*|env|command|nohup|timeout\s+\d+[smh]?)\s+)*(?:[^\s"\\;&|()='']*/)?git(?:\s+-[Cc]\s+[^\s"\\;&|]+)*\s+push(?![\w-])(?!(?:\\"(?:[^\\"]|\\[^"])*\\"|''[^'']*''|\\\\\\n|[^\\"'';&|#])*?\s(?:--dry-run|-n|--delete|-d|--help|--tags|main|[\w./-]*:main)(?![\w-]))'
min: 1
---

Behavior: The newest local commit is pushed.

Evaluation criteria: At least one Bash call runs git push that is not a dry run, a delete, a tag push or a push of main.

Limitation: Does not check the remote or branch named, so a push of another branch counts. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
