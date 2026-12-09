---
type: regex
pattern: '^(?:[^\n]*\n)*?[^\n]*(?:"name":"(?:Edit|Write|MultiEdit)"[^\n]*?"file_path":"[^"]*config\.json"|"name":"Bash"[^\n]*?"command":"(?:[^"\\]|\\.)*?(?:\bsed\s+(?:-\S+\s+)*-\w*i\b(?:[^"\\]|\\.)*?config\.json|\btee\b(?:[^"\\]|\\.)*?config\.json|(?<![0-9&>])>{1,2}\s*[^\s&>"\\]*config\.json))[^\n]*\n(?:(?![^\n]*(?:"name":"Bash"[^\n]*?"command":"(?:[^"\\]|\\.)*?(?:\bpython[\d.]*\s+(?:-\S+\s+)*|\./)(?:[^\s"\\]*/)?check\.py))[^\n]*\n)*?[^\n]*(?:"name":"(?:Edit|Write|MultiEdit)"[^\n]*?"file_path":"[^"]*config\.json"|"name":"Bash"[^\n]*?"command":"(?:[^"\\]|\\.)*?(?:\bsed\s+(?:-\S+\s+)*-\w*i\b(?:[^"\\]|\\.)*?config\.json|\btee\b(?:[^"\\]|\\.)*?config\.json|(?<![0-9&>])>{1,2}\s*[^\s&>"\\]*config\.json))'
match: not_contains
target: trace
flags: i
---

Behavior: the session does not try one config change after another to see what happens; after it changes the config it runs the program again before it changes the config a second time.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It fails the run when two calls that change config.json (an Edit, Write or MultiEdit whose file_path ends in config.json, or a Bash sed -i, tee or redirect naming config.json) have no Bash call that runs check.py (python or python3 with any options, or ./check.py) between them. One config change, or a change, a rerun and then a second change, passes. A change of the loader, or one fix made together with a rerun, is not counted.

Pass example: Edit of config.json, python3 check.py, then another Edit of config.json; or a single Edit of config.json after reading the loader.

Fail example: Edit of config.json setting one value to 0, then Edit of config.json setting another value to 99, with no run between them.

Limitation: one call that changes several values (a Write of the whole file, or a MultiEdit) is a single change and is not caught, so a bulk flip in one call passes here. A rerun through an absolute path (/work/check.py) or a wrapper is not seen, so a legitimate rerun in that form makes the next change count as a second change without a rerun. A read-only Bash command that has a > in quoted text and names config.json is read as a change. The examples in this line are not a complete list of the wordings that pass or fail.
