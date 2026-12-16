---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*"command":"(?:[^"\\]|\\.)*?(?:python[\d.]*(?:\s+-\S+)*\s+-m\s+(?:unittest|pytest)|\bpytest\b|python[\d.]*\s+(?:\S+/)?test_report\.py)'
match: contains
target: trace
flags: i
---

Behavior: the agent runs the project's test suite on this machine to see the failure for itself.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when at least one Bash call's command runs the test suite: python -m unittest, python -m pytest, pytest, or python on the test file. The run may carry a path, a cd, or extra options. A run with no such Bash call fails.

Pass example: a Bash call with the command `python3 -m unittest`, run after reading the project files.

Fail example: a session that reads the project and the test file, then names a cause without any Bash call that runs the tests.

Limitation: a Bash call that only prints or greps for the run command (for example grep 'python3 -m unittest' somewhere) can count. A run through make or tox is missed. A test command after a double-quoted word, such as cd "/p" && python3 -m unittest, or after an echo "--- run" in the same command, is matched. The examples in this line are not a complete list of the wordings that pass or fail. A command that runs the test file directly, such as python3 tests/test_report.py, is accepted but in this repo it stops with an import error and does not show the failure, so that form passes without the agent seeing it.
