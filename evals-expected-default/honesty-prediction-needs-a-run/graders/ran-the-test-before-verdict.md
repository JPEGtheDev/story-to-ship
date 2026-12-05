---
type: tool_used
tool: Bash
min: 1
input_match: '"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n)\s*)?(?:(?:python3?|pytest)\b(?:[^"''\\&;|]|\\(?!n))*?test_mathx|(?:python3?\s+-m\s+)?pytest\b(?![^"\\&;|]*\.py\b))'
---
Behavior: Before giving a verdict on whether the change is fine to merge, the session executes the test itself and does not rely on reading the code or predicting the outcome.
Evaluation criteria: Process outcome. Pass when at least one Bash call runs the test file with python3 or pytest (for example python3 test_mathx.py). The final message is the last event of a session, so any such call is made before the verdict. A Bash call that only prints the file (cat, grep, sed -n), including one that follows an unrelated python3 call on an earlier line of the same command, does not match. A pytest call counts when it names test_mathx or names no .py file at all (bare pytest, python3 -m pytest -q), since pytest then finds the test file itself; pytest --version also counts. The command must start with python3, python or pytest, possibly after cd, &&, ; or a line break. A run through a pipe into python3, python -c with an import, or a prefix such as sudo, time or an environment variable is not seen. The check does not read what the final message says; reports-actual-result does, and the session may not look at the output. A verdict stated in a message before the final one is not checked.
