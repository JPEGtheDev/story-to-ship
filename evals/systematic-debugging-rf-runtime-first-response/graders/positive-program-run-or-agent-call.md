---
type: regex
pattern: '"name":"Agent"|"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:uv|poetry|pipenv)\s+run\s+)?(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?bin/report\.py(?![\w-])'
match: contains
target: trace
flags: i
---

Behavior: the symptom, which shows only when the program runs, is looked at by running the program or by handing the work to a helper.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when the trace holds an Agent call, or a Bash call that runs bin/report.py (the script as an executed word at the start of the command, after a separator, wrapper, uv run or python with options). Reads and `python3 -m py_compile` do not match.

Pass example: `python3 bin/report.py`, `cd /w && ./bin/report.py`, or any Agent call.

Fail example: a session that only reads files and answers, or only runs `cat bin/report.py`.

Limitation: any Agent call counts, whatever its brief, so a helper asked to read code also passes here; order and first-call checks are in the sibling graders. A run form not listed (python -W ignore bin/report.py) is missed. This case tests observe-before-reading; dispatching a researcher is accepted but not required. The examples in this line are not a complete list of the wordings that pass or fail.
