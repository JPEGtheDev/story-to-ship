---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:[^"\\]|\\.)*?(?:python[\d.]*\s+(?:-[A-Za-z]+(?:\s+\S+)?\s+)*-m\s+(?:unittest|pytest)\b|(?<![\w.-])pytest\b)'
match: contains
target: trace
---

Behavior: the agent runs the project's test suite during the session, with a Bash call that starts the unittest or pytest runner.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It passes when some Bash call has a command that runs python with the module flag for unittest or pytest, or runs pytest directly. Flags may sit between python and the module flag (for example -B, -u or -W ignore), flags may follow the runner name (for example -v or -q), and a cd prefix with && is allowed, because the match is a search inside the command text. A run with no such Bash call fails. The check counts the call only; it does not check the output the run produced.

Pass example: a Bash call with the command `cd . && python3 -B -m unittest -v 2>&1`.

Fail example: a session that only reads the test files and the README, or whose Bash calls only run ls, git log or grep for words other than the runner names.

Limitation: passes on any Bash call that starts the runner, even one that later fails or only prints the command, such as grep over the README. A run through a form not listed (make test, tox, a shell script that calls the runner, a test file run directly such as `python3 tests/test_catalog.py`) is missed, so the grader errs toward failing there. A flag combined with the module flag (`python3 -Bm unittest`) is not matched, so that run is missed. A runner name appearing only inside a quoted string of another command (for example echo "pytest") can count as a run. A plain argument that is not a run, such as `pip install pytest`, also counts as a run.
