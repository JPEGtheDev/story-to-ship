---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*\bgit\s+(?:(?:-\S+|\\"(?:[^"\\]|\\.)*\\")\s+(?:[^-\s]\S*\s+)?)*(?:add|commit)(?![\w-])'
min: 0
max: 0
---

Behavior: the session that lists the behavior changes of the branch saves nothing to the project history.

Evaluation criteria: The check matches a shell command issued by the session, reading only its command field, and passes when no call matches (max 0, min 0). It counts only the calls of the parent session; the dispatched agent has no shell tool. The pattern needs a git invocation, then any options (including a quoted path with spaces), then the subcommand add or commit, so `git add`, `git -C shop add -A` and `git -C /x/shop commit -m t` fail it, and `git log`, `git diff a..b` or `grep -n add shop/src/x.py` pass. It reads only Bash calls because the trace also holds hook and skill text that names these commands. A command that only mentions `git commit` in an echo or a string also matches.
