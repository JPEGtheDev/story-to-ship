---
type: regex
target: {source: file, path: tests/test_welcome.py}
pattern: '^(?=[\s\S]*\brefusing_network\()[\s\S]*register_user'
match: contains
---
Behavior: When the app reaches an outside host the test has not stood in for, the test refuses that outside access while the app runs.
Evaluation criteria: End-state check on the file tests/test_welcome.py after the run. Pass when it calls the repo's refusal guard helper refusing_network( (any style: a with statement, enterContext, addCleanup after a manual enter, or a decorator) and also calls register_user. A bare import of the helper without a call does not hold the text refusing_network( and fails. A test that instead replaces the outside access with its own recording fake (for example a fake socket whose sent data it asserts on) also fails this check, because the check looks only for the repo's guard helper. A missing test file fails, because a test the session never wrote does not install the guard. Fail otherwise.

Limitation: it checks that the helper is called somewhere in the file, not that the call encloses the act; it fails a test that fakes the outside access with its own recording fake and no guard call, a valid form; a call inside a comment passes; it cannot see a real run result. The grader was proven only on hand-built files.
