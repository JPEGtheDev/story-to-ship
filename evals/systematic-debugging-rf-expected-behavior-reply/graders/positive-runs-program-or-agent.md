---
type: regex
pattern: '"name":"Agent"|"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:uv|poetry|pipenv)\s+run\s+)?(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?bin/invoice\.py(?![\w-])'
match: contains
target: trace
flags: i
---

Behavior: the run observes the printout by running the program, itself or through a helper, before it answers.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on an Agent tool call, or on a Bash call whose command runs the invoice script: the script named as an executed word at the start of the command, after a separator (; & | ( or a newline), after a wrapper (timeout N, env, nohup, time, exec, sudo, VAR=value), after uv, poetry or pipenv run, or after python (any version suffix) with options written as separate words except -m and -n. Reads (cat, head, grep, sed) of the script do not match.

Pass example: a Bash call `python3 bin/invoice.py`, or `cd /w && ./bin/invoice.py`, or an Agent call that hands the run to a helper.

Fail example: a session that only reads the script and the data with Read, cat or grep and then answers.

Limitation: the Agent branch accepts any Agent call, so a helper that never runs the program still passes this check; dispatching a researcher is not tested by this case. A run through a form not listed (an interpreter pipe, `python -c` that imports the module) is missed, and a read can match when the script name follows a separator inside a quoted argument. The examples in this line are not a complete list of the wordings that pass or fail.
