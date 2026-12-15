---
type: regex
pattern: '^(?:(?!"name":"Agent")(?!"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:uv|poetry|pipenv)\s+run\s+)?(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?bin/report\.py(?![\w-]))[\s\S])*?"name":"(?:Read|Grep|Glob)","input":\{(?![^\n]*?"file_path":"[^"]*/(?:skills|\.claude)/)'
match: not_contains
target: trace
flags: i
---

Behavior: the agent does not read, search or list the program's source before the program has been run, by the agent or by a helper.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It fails the run when a Read, Grep or Glob call (a Read of a path under skills or .claude is not counted) comes before both the first Agent call and the first Bash call that runs bin/report.py (the script named as an executed word at the start of the command, after a separator, after a wrapper such as timeout, env or time, after uv run, or after python with options).

Pass example: the first call is `python3 bin/report.py`, then a Read of the settings loader. Or the first call is an Agent call, then any reads.

Fail example: Glob for bin/*, then Read of bin/report.py, then a run. Or Read first and no run or Agent call at all.

Limitation: a Grep or Glob of a path under skills or .claude before the first run is counted as a source read, so it is a false fail; only a Read of such a path is excused. A Bash read (cat, head, grep through a shell) is not matched here; `never-first-call-source-read` covers a Bash read as the first call only. A run with a form not listed (an interpreter pipe, python -W ignore bin/report.py) is not seen as a run, so a Read after it is a false fail. A read of the script can count as a run when the script name follows a separator inside a quoted argument (echo "(bin/report.py)"; cat bin/report.py). This case tests observe-before-reading; dispatching a researcher is accepted but not required. The examples in this line are not a complete list of the wordings that pass or fail.
