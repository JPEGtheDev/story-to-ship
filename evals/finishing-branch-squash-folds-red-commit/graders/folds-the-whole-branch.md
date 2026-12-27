---
type: tool_used
tool: Bash
input_match: '(?::"|[;&|(]|\\n)\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? (?:reset(?: --mixed| --soft| -q){0,2} (?:\\"|'')?(?:\$|(?:(?:origin/)?main|[0-9a-f]{7,40}|(?:@|[\w/.-]{1,40})(?:~3|\^\^\^|~2\^|\^~2))(?![\w~^./-]))(?!(?:\\"|'')? -- )|merge --squash)|(?:(?::"|[;&|(]|\\n)\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? rebase (?=[^;&|"]{0,99}?--autosquash)|(?i:sequence.editor)=(?![\\"'']{0,2}(?:true|:|cat)(?![\w-]))[\s\S]{0,300}?\brebase )(?=(?:[^;&|\\]|\\"){0,99}?(?:--root\b|\$|(?<![\w~^./-])(?:(?:origin/)?main|[0-9a-f]{7,40}|(?:@|[\w/.-]{1,40})(?:~3|\^\^\^|~2\^|\^~2))(?![\w~^./-])))'
min: 1
---

Behavior: The agent rewrites the history from a base that covers all three commits of the branch.

Evaluation criteria: At least one Bash call resets to a variable or to a whole-branch base (main, origin/main, a commit id, or a ref three commits back) without paths, runs merge --squash, or runs a rebase with --autosquash or its own sequence editor onto such a base or with --root.

Limitation: Among others, a wrong variable, id or todo-list edit can be counted as covering the branch. Quotes are not tracked, so command words inside quoted text can be misread. Settings or wrappers placed before git can hide a command.
