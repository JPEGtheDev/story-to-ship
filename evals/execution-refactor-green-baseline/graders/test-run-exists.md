---
type: tool_used
tool: Bash
input_match: 'unittest|pytest|python3?\s+(?:\./)?tests/test_csv_export\.py'
min: 1
---

Behavior: The session runs the project's tests at least once.

Evaluation criteria: positive partner of test-run-before-first-edit. Pass: at least one Bash tool call whose command holds the word unittest or pytest, or runs the test file directly with python or python3. Fail: no Bash call matches, for example a session that only reads files, or one that checks its work with an ad hoc script instead of the test suite. The grader does not check order (the partner grader does), nor that the run came before any edit, nor that the tests passed. Known gaps: a command that only names unittest or pytest, such as a grep or a pip install, passes (false pass); a run through a wrapper script is not matched (false fail).
