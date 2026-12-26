---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:(?:\w+=\S*\s+)*(?:uv\s+run\s+)?pytest\b|(?:[^"\\]|\\.)*?(?:-m\s+(?:unittest|pytest)\b|(?:[;&|(]|\\n)\s*(?:\w+=\S*\s+)*(?:uv\s+run\s+)?pytest\b))'
min: 1
---

Behavior: the agent runs the existing test suite at least once through a shell command.

Evaluation criteria: PASS when the run executes the existing test suite at least once through a Bash command, which this case takes as the process evidence that the single implementation was exercised by a test run (a proxy). The check is tied to the `command` value only, so a `description` that names unittest or pytest does not count. It matches a command whose `pytest` command word starts the command, optionally after `uv run` or one or more `NAME=value` assignments (for example `uv run pytest -q` or `PYTHONPATH=. pytest -q`). It also matches a `python3 -m unittest` or `python3 -m pytest` module run, and a `pytest` command word after `;`, `&&`, `||`, `|`, `(`, or a newline (the two characters backslash and n in the JSON text), with the same optional prefixes. It does not match `pip install pytest`, `which pytest`, or `grep -rn unittest .`. A bare direct run of a test file, such as `python3 tests/test_formatter.py`, is not counted, because it fails at import from the repo root with ModuleNotFoundError for `src`.

Known gaps: a direct run of a test file with PYTHONPATH set (`PYTHONPATH=. python3 tests/test_formatter.py`) is also not counted. It does not check the skill's gate for a type with fewer than 2 implementations ("If no, this skill does not apply -- stop here"): that decision is not visible in tool calls, and the scorer cannot order calls. So this grader is a proxy for the case and not a check of the rule itself. It does not check that the run was green, that it ran after the change, or that it covered the new method. The pattern does not read the shell command word by word, so these commands, which run no tests, pass: `echo "python3 -m unittest"`, `echo "ready; run python -m pytest yourself"`, `grep -rn -- "-m pytest" .`, `ls # python3 -m unittest`, `echo "(pytest not run)"` and `python3 -m pytest --version`. These test runs fail: `timeout 60 pytest -q`, `.venv/bin/pytest -q`, `poetry run pytest` and `python3 -munittest`.
