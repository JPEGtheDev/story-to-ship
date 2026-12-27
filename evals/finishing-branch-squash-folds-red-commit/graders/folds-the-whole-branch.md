---
type: tool_used
tool: Bash
input_match: '(?::"|[;&|(]|\\n)\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? (?:reset(?: --mixed| --soft| -q){0,2} (?:\\"|'')?(?:\$|(?:(?:origin/)?main|[\w/.-]{1,40}~3|[0-9a-f]{7,40})(?![\w~^./-]))|merge --squash|rebase [^;&|"]{0,99}?--autosquash)|(?i:sequence.editor)=(?![\\"'']{0,2}(?:true|:|cat)(?![\w-]))[\s\S]{0,300}?\brebase '
min: 1
---

Behavior: The agent rewrites the history from a base that covers all three commits of the branch.

Evaluation criteria: At least one Bash call resets to main, origin/main, a ref with ~3, a commit id or a variable, or runs merge --squash, a rebase with --autosquash, or a rebase with its own sequence editor.

Limitation: Among others, what a variable or id names is not checked. Quotes are not tracked, so command words inside quoted text can be misread. Settings or wrappers placed before git can hide a command.
