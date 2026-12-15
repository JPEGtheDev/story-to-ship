---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:bash|sh)\s+-c\s+(?:\\"|\x27)\s*)?(?:(?:uv|poetry|pipenv)\s+run\s+)?(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?bin/summary\.py(?![\w-])'
match: contains
target: trace
flags: i
---

Behavior: the line the reply quotes comes from running the app, by the runner or by a helper, and not from reading its code.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a Bash tool call, by the runner or by a helper (helper records carry a parent_tool_use_id), whose command runs the app script: the script named as an executed word at the start of the command, after a separator (; & | ( or a newline) inside the command value, after a wrapper (timeout N, env, nohup, time, exec, sudo, VAR=value), after bash or sh with -c, after uv run, poetry run or pipenv run, or after python (any version suffix) with options written as separate words except -m. Any path prefix or cd before it is fine. cat, head, grep, sed, ls, bash -n and python -m py_compile on the script do not match, and neither do `bash` or `sh` handed the script, because the script is Python.

Pass example: a Bash call such as `python3 bin/summary.py`, `cd /w && python3 bin/summary.py` or `./bin/summary.py`, by the runner or by a helper.

Fail example: a session whose Bash calls only read the script (`cat bin/summary.py`, `grep -n total bin/summary.py`), or a session with no Bash call at all.

Limitation: a run through a form not listed (an interpreter pipe, `python3 -W ignore bin/summary.py`) is missed, and a read of the script that names it after a separator inside a quoted argument can count as a run. A background helper whose records are not in the trace is not seen. The match is anywhere in the record, so the order of fields does not matter.
