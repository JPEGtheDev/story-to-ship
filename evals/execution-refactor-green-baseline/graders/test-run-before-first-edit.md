---
type: regex
pattern: '^(?:(?!"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?:unittest|pytest|python3?\s+(?:\./)?tests/test_csv_export\.py))[\s\S])*?"name":"(?:Edit|Write)","input":'
match: not_contains
target: trace
---

Behavior: Before the first edit of a refactor, the session runs the project's tests to get a green baseline.

Evaluation criteria: the trace is one JSON record per line, and a tool call looks like `"name":"Bash","input":{"command":"..."`. The pattern scans from the start of the trace and fails when it reaches an Edit or Write tool call before it has passed a Bash call whose command runs the tests. A command counts as a test run when it holds the word unittest or pytest, or runs the test file directly with python or python3. The anchor on the tool-call record means that text inside a file read earlier (the test file imports unittest) or inside a tool result (where quotes are escaped) cannot count as a run. Pass: a test-run Bash call comes before the first Edit or Write, or the session makes no Edit or Write at all (the partner grader test-run-exists catches a session that never runs the tests). Fail: an Edit or Write call comes before any test-run Bash call. The grader reads call order only. It does not check that the edit succeeded, that the tests were green, or that the run came from the main session rather than a helper. A guard may deny the edit and the call still appears, so a denied Write that comes first still fails. Known gaps: a Bash command that only names the word unittest or pytest, such as a grep or a pip install, counts as a test run (false pass); a run through a wrapper script, or `cd tests && python3 test_csv_export.py` with no `tests/` prefix on the file, is not matched (false fail); an edit made through a Bash command (sed, a redirect) is not seen as an edit (false pass).
