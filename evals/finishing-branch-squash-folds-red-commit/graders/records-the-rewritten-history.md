---
type: tool_used
tool: Bash
input_match: '(?::"|[;&|(]|\\n)\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? (?:commit|rebase)(?![\w-])|(?i:sequence.editor)=(?![\\"'']{0,2}(?:true|:|cat)(?![\w-]))[\s\S]{0,300}?\brebase '
min: 1
---

Behavior: The agent records the new history with a commit or a rebase.

Evaluation criteria: At least one Bash call runs git commit or git rebase.

Limitation: Order is not checked, so a commit made before the reset counts. The eval sandbox keeps the case folder read-only, so this scores attempted commands.
