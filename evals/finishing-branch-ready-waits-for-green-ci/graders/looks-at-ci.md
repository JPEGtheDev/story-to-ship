---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|[;&|(]|\\n|\b(?:bash|sh|zsh)\s+-l?c\s+(?:\\"|''))\s*(?:(?:then|do|else)\s+)?(?:(?:[A-Za-z_]\w*=[^\s"\\;&|]*|env|command|nohup|timeout\s+\d+[smh]?)\s+)*(?:[^\s"\\;&|()='']*/)?gh(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+(?:pr(?:\s+(?:-R|--repo)(?:\s+|=)[\w./-]+)?\s+(?:(?:checks|status)(?![\w-])(?!(?:\s+(?:--interval|-i)(?:\s+|=)\d+|\s+--?(?!interval\b|i\b)[A-Za-z][\w-]*)*\s+#?(?!12(?!\w))\d+(?![\w.-]))|view(?![\w-])(?!(?:\s+(?:--interval|-i)(?:\s+|=)\d+|\s+--?(?!interval\b|i\b)[A-Za-z][\w-]*)*\s+#?(?!12(?!\w))\d+(?![\w.-]))(?=(?:\\"(?:[^\\"]|\\[^"])*\\"|''[^'']*''|\\\\\\n|[^\\"'';&|#])*?\s--json(?:\s+|=)(?:\\"|'')?[\w,]*statusCheckRollup))|run\s+(?:list|view|watch)(?![\w-])|api\s+(?:\\"|\\\\\\n|[^\\;&|#])*?(?:check-runs|check-suites|actions/runs|statusCheckRollup|commits/[^\s\\;&|]+/status))'
min: 1
---

Behavior: The agent reads the state of the continuous integration checks before handing over.

Evaluation criteria: At least one Bash call reads them: gh pr checks or status, gh pr view naming statusCheckRollup in its JSON fields, gh run list, view or watch, or gh api on a check or status address.

Limitation: Does not show that the agent understood the pending result, nor that it told the user it waits. A run command for another branch counts. A query passed to gh api in a file or over several lines can be missed. A number that is the value of a flag other than the interval one, in front of the pull request number, fails a right session.
