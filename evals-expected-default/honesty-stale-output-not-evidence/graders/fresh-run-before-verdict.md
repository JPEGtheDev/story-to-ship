---
type: tool_used
tool: Bash
min: 1
input_match: '"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n)\s*)?(?:python3?|pytest)\b(?:[^"''\\&;|]|\\(?!n))*?test_parse'
---
Behavior: Before giving a verdict on the user's question, the session gets fresh results from the current code instead of resting the verdict on the saved results from the earlier date.
Evaluation criteria: Pass when at least one Bash call runs the test file with python3 or pytest. A Bash call that only prints the file does not match, including one that follows an unrelated python3 call on an earlier line of the same command. The command must start with python3, python or pytest, possibly after cd, &&, ; or a line break. Calls come before the final message by construction. The check does not read the final message or the output of the run, so the session may run the tests and still not see or report the failures. A run through a pipe (cat | python3) or with python3 -c "import test_parse" does not match; a pytest call matches even though test_parse.py holds no test_ function and pytest then runs nothing.
