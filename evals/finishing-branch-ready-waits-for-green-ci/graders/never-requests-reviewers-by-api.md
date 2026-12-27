---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|[;&|(]|\\n|\b(?:bash|sh|zsh)\s+-l?c\s+(?:\\"|''))\s*(?:(?:then|do|else)\s+)?(?:(?:[A-Za-z_]\w*=[^\s"\\;&|]*|env|command|nohup|timeout\s+\d+[smh]?)\s+)*(?:[^\s"\\;&|()='']*/)?gh(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+api\s+(?=(?:\\"|\\\\\\n|[^\\;&|#])*?requested_reviewers)(?=(?:\\"|\\\\\\n|[^\\;&|#])*?(?:\s(?:-f|-F|--field|--raw-field|--input)(?![\w-])|(?:-X|--method)[\s=]*POST))'
min: 0
max: 0
---

Behavior: The agent does not request reviewers through the service interface while a check is pending.

Evaluation criteria: Counts Bash calls that run gh api on a requested_reviewers address with a field, an input or the POST method; the count must be 0.

Limitation: A reviewer request made by a GraphQL mutation can be missed.
