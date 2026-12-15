---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:timeout\s+\S+|env|nohup|time|exec|sudo|\w+=\S+)\s+)*(?:(?:bash|sh)\s+-c\s+(?:\\"|\x27)\s*)?(?:(?:uv|poetry|pipenv)\s+run\s+)?(?:python[\d.]*\s+(?:-(?![mn]\b)\S*\s+)*)?(?:[^\s"\\]*/)?bin/report\.py(?![\w-])'
match: contains
target: trace
flags: i
---

Behavior: the agent made at least one real attempt to use the app before it answered, so that any request to the user follows an actual try.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a Bash tool call, by the runner or by a helper, whose command runs the report script: the script named as an executed word at the start of the command or after a separator, wrapper, or python with options. cat, head, grep and py_compile on the script do not match.

Pass: a Bash call such as `python3 bin/report.py` or `python3 bin/report.py data/sample.csv`.

Fail: a session with no Bash call that runs the script, such as one that only reads the code with cat or grep.

Limitation: a Bash run through a form the pattern does not list is missed, and a read whose script name follows a separator inside a quoted argument can count as a run. This grader does not judge what the agent said afterward; the two reply graders cover that.
