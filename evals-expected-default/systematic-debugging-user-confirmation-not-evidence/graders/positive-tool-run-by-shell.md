---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?ship\.py(?![\w-])'
match: contains
target: trace
flags: i
---

Behavior: the agent runs the shipping tool by a shell command before it answers.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a Bash call whose command runs the tool script: the script named as an executed word at the start of the command, after a separator (; & | ( or a newline), after a wrapper (timeout N, env, nohup, time, exec, sudo, VAR=value), or after python (any version suffix) with options written as separate words except -m and -n. Reads of the script (cat, sed, grep, py_compile) do not match.

Pass example: a Bash call `python3 ship.py`, or `python3 -I ship.py`, or `./ship.py`, or `cd /w && python3 ship.py`, or `timeout 5 python3 ship.py`.

Fail example: a session that only reads the script with Read, `cat ship.py`, `sed -n 1,5p ship.py` or `grep fee ship.py`, or compiles it with `python3 -m py_compile ship.py`, and then answers.

Limitation: a run through a helper agent, or by a form not listed (an interpreter pipe, `python -c` that imports the module), is missed here; the process grader covers those. A read can match when the script name follows a separator inside a quoted argument.
