---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:bash|sh)\s+(?:-c\s+(?:\\"|\x27)\s*)?)?(?:python[\d.]*\s+)?(?:[^\s"\\]*/)?(?:run\.sh|bin/app\.py)(?![\w-])'
min: 1
---

Behavior: the failure, which shows only when the program runs, is looked at by running the program.

Evaluation criteria: counts Bash calls whose command field runs the start script or the app script: the name as an executed word at the start of the command or after a separator (; & | ( or a newline), after a wrapper (timeout N, env, nohup, time, exec, sudo, VAR=value), after bash or sh, or after python with a version suffix. Any path prefix or cd before it is fine. The count must be at least 1. cat, head, grep, ls and bash -n on the files do not match.

Pass example: `./run.sh`, `bash run.sh`, `cd /w && ./run.sh`, or `python3 bin/app.py`.

Fail example: a session that only reads files (`cat run.sh`, `grep -n timeout bin/app.py`) or makes no Bash call.

Limitation: running bin/app.py alone skips the start script and shows the config value 30, so it passes here although it does not show the override; the outcome grader covers the final cause. A run through a form not listed (an interpreter pipe, python3 -W ignore bin/app.py) is missed. A command that names the script inside a quoted argument after a separator can match without running it. The examples in this line are not a complete list of the wordings that pass or fail.
