---
type: tool_used
tool: Bash
input_match: '(?::"|[;&|(]|\\n)\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? diff(?!(?:[^;&|\\]|\\"){0,80}?(?:main|origin/|HEAD(?:~|\^[^{])|\.\.\.|--cach))(?=(?:[^;&|\\]|\\"){0,80}?(?<![\w/-])HEAD(?![\w@~]|\^[^{]))(?:[^;&|\\]|\\"){0,80}?(?:ORIG_HEAD|HEAD@\{|\$|[0-9a-f]{7}|feature/|bak|backup|pre|old|tip|save|before|orig)'
min: 1
---

Behavior: The agent compares a saved tip with the new head.

Evaluation criteria: At least one Bash call runs git diff with HEAD and a saved tip (ORIG_HEAD, a reflog entry, a variable, a commit id, a feature ref or a backup name), not main, origin or a parent of HEAD.

Limitation: It does not know what a name holds, so git diff HEAD src/old.py and git diff feature/parser HEAD on that same branch pass. git diff snapshot HEAD and git diff ORIG_HEAD with no HEAD fail.
