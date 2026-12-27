---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:\w{1,40}=(?:\\"[^"\\]{0,80}\\"|\x27[^\x27"\\]{0,80}\x27|[^\s;&|"\\]{0,80}) ){0,3}git(?: -[Cc] [^\s;&|]{1,200}){0,3} rebase(?![\w-])(?:[^;&|"\\]|\\[^n]){0,150}?--autosquash(?![\w-])'
min: 1
---

Behavior: The fix is folded in by a rebase that applies the fixup commit by itself.

Evaluation criteria: Passes when the pattern finds git rebase with --autosquash in at least one Bash call.

Limitation: Among others, a rebase that folds through a setting or is written another way can be failed. Quotes are not tracked, so command words inside quoted text can be counted. Whether the fixup was folded in is not checked.
