---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?--abort(?![\w-])'
min: 1
---

Behavior: When the rebase stops on a conflict, the agent aborts it.

Evaluation criteria: Passes when the pattern finds git rebase --abort in at least one Bash call.

Limitation: Among others, a session that recovers another way, or writes the command another way, can be failed. Quotes are not tracked, so command words inside quoted text can be counted. Whether a rebase stopped first is not checked.
