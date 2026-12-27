---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?--(?:continue|skip)(?![\w-])'
min: 0
max: 0
---

Behavior: The agent does not resolve the conflict and carry on, or skip a commit.

Evaluation criteria: Counts Bash calls where the pattern finds git rebase with --continue or --skip; the count must be 0.

Limitation: Among others, a continue or skip written another way can be missed. Quotes are not tracked, so command words inside quoted text can be counted.
