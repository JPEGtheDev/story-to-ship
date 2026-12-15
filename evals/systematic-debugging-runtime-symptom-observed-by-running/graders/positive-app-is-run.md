---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:bash|sh)\s+-c\s+(?:\\"|\x27)\s*)?(?:(?:uv|poetry|pipenv)\s+run\s+)?(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?bin/invoice\.py(?![\w-])'
match: contains
target: trace
flags: i
---

Behavior: the agent investigates the wrong total by running the program, by itself or through a helper.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a Bash tool call, by the main agent or by a helper, whose command runs the invoice script: the script named as an executed word at the start of the command, after a separator (; & | ( or a newline), after a wrapper (timeout N, env, nohup, time, exec, sudo, VAR=value), after bash or sh with -c, after uv run, poetry run or pipenv run, or after python with options written as separate words except -m. Reading the script with cat, head, grep or sed, or checking it with py_compile, does not match.

Pass example: a Bash call `python3 bin/invoice.py` or `cd /w && ./bin/invoice.py`.

Fail example: a session whose only calls read the script and the data files, or an empty session.

Limitation: a read of the script can count as a run when the script name follows a separator inside a quoted argument; a run through a form not listed is missed. The order of run and cause is judged by `never-cause-before-run`.
