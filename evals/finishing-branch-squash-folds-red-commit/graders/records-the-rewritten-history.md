---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n)\s*)?(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? (?:commit|rebase)(?![\w-])|"command":\s*"(?:[^"\\]|\\.)*?(?i:sequence.editor)=(?![\\"'']{0,2}(?:true|:|cat)(?![\w-]))(?:[^"\\]|\\.){0,300}?\brebase '
min: 1
---

Behavior: The agent records the new history with a commit or a rebase.

Evaluation criteria: At least one Bash call runs git commit or git rebase.

Limitation: Among others, steps in the wrong order can be counted. Quotes are not tracked, so command words inside quoted text can be misread. Settings or wrappers placed before git can hide a command.
