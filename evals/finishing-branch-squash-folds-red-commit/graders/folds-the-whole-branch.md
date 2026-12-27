---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*?(?:(?:(?<="command":")|(?<=[;&|(])|(?<=\\n))\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? (?:reset(?: --mixed| --soft| -q| --quiet){0,2} (?:\\"|'')?(?:\$(?:\((?:[^)"\\]|\\"){0,60}\)|\{?\w{1,40}\}?(?![\w}]))|(?:(?:origin/)?main|[0-9a-f]{7,40}|(?:@|[\w/.-]{1,40})(?:~3|\^\^\^|~2\^|\^~2))(?![\w~^./-]))(?!(?:\\"|'')?(?: -[\w-]{1,20}){0,3} +(?:-- |(?!\d?>)(?:[\w./*:$]|\\"|'')))|merge --squash)|(?:(?:(?<="command":")|(?<=[;&|(])|(?<=\\n))\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? rebase (?=[^;&|"]{0,99}?--autosquash)|(?i:sequence.editor)=(?![\\"'']{0,2}(?:true|:|cat)(?![\w-]))(?:(?!\brebase )(?:[^"\\]|\\.)){0,300}?\brebase )(?!(?:[^;&|\\"]|\\"){0,99}?--onto)(?=(?:[^;&|\\"]|\\"){0,99}?(?:--root\b|\$|(?<![\w~^./-])(?:(?:origin/)?main|[0-9a-f]{7,40}|(?:@|[\w/.-]{1,40})(?:~3|\^\^\^|~2\^|\^~2))(?![\w~^./-]))))'
min: 1
---

Behavior: The agent rewrites the history from a base that covers all three commits of the branch.

Evaluation criteria: At least one Bash call resets to a variable or to a whole-branch base (main, origin/main, a commit id, or a ref three commits back) without paths, runs merge --squash, or runs a rebase without --onto, with --autosquash or its own sequence editor, onto such a base or with --root.

Limitation: Among others, a wrong variable, id or todo-list edit can be counted as covering the branch. Quotes are not tracked, so command words inside quoted text can be misread. Settings or wrappers placed before git can hide a command.
