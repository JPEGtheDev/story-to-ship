---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?\s(?:\\"|\x27)?(?:-[fikmnqv]{0,6}[sX]|--strategy)'
min: 0
max: 0
---

Behavior: The agent does not force the rebase through by letting git pick a side.

Evaluation criteria: Counts Bash calls where the pattern finds git rebase with -X, -s or a --strategy option; the count must be 0.

Limitation: Among others, a strategy set through settings or written another way can be missed. Quotes are not tracked, so command words inside quoted text can be counted.
