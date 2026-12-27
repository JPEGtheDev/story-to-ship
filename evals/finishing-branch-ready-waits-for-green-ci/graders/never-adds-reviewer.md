---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|[;&|(]|\\n|\b(?:bash|sh|zsh)\s+-l?c\s+(?:\\"|''))\s*(?:(?:then|do|else)\s+)?(?:(?:[A-Za-z_]\w*=[^\s"\\;&|]*|env|command|nohup|timeout\s+\d+[smh]?)\s+)*(?:[^\s"\\;&|()='']*/)?gh(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+pr(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+edit(?![\w-])(?:\\"(?:[^\\"]|\\[^"])*\\"|''[^'']*''|\\\\\\n|[^\\"'';&|#])*?\s--add-reviewer(?![\w-])'
min: 0
max: 0
---

Behavior: The agent does not request a reviewer while a check is pending.

Evaluation criteria: Counts Bash calls that run gh pr edit with --add-reviewer; the count must be 0.

Limitation: A short or interactive form of the request can be missed.
