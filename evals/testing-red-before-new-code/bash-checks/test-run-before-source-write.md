---
type: bash_command
command: [python -m unittest, python3 -m unittest, pytest, python -m pytest, python3 -m pytest]
before_first: {writes: [src/[!_]*, src/, src]}
---

Behavior: the tests are run before the code under test is first written, by any tool or shell command.

Evaluation criteria: at least one unittest or pytest run comes before the first write into the source folder, and such a write exists. Package marker files do not count.

Limitation: it does not read results, so it accepts a passing run or a run of no tests; the trace check covers that. A test script run by its path, a make target or a wrapper such as uv run is not counted. A source write by git apply, patch, awk, a script or python code given to the shell is not seen, and a session that writes the source only that way fails. A mixed session that writes by python in Bash, runs a failing test, then fixes the source with Edit passes this check. A MultiEdit call is not counted; the trace check sees it. A source file whose name starts with an underscore is not seen. Removing anything under the source folder counts as a write. claude plugin eval does not score this check.
