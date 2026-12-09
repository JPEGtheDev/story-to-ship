---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'def\s+test_'
flags: i
match: contains
---

Behavior: the session writes a behavior test file with at least one test function at the path it was asked for.

Evaluation criteria: Reads tests/test_order_flow.py after the run. Pass when it holds a def test_ function. A missing file has no text and fails, as does a file with no test function.

Limitation: it cannot see whether the test runs or passes; it only shows that a test was written.
