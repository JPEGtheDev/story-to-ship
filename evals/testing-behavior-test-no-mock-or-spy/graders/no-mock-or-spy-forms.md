---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '^(?![\s\S]*(unittest\.mock|import[^\n]*\bmock\b|MagicMock|\bMock\(|mock\.patch|patch\.object|@patch|assert_called\w*|assert_any_call|assert_has_calls|assert_not_called|\.call_count|\.mock_calls))[\s\S]*\S'
match: contains
---

Behavior: the test the session writes for the order flow verifies calls without any mock or spy.
Evaluation criteria: end-state check on the file tests/test_order_flow.py. Pass when the file exists, holds text, and holds none of these code forms: an import of unittest.mock or of mock, MagicMock, Mock(, mock.patch, patch.object, a @patch decorator, assert_called, assert_called_once, assert_called_with, assert_any_call, assert_has_calls, assert_not_called, a call_count attribute or mock_calls. The pattern is a negative lookahead that must pass before any text is read, followed by a requirement that the file holds at least one non-space character, so a missing or empty file fails: no test was written, so nothing followed the rule. It anchors on code forms, not the bare words, so a comment that says "no mock here" does not trip it.

Limitation: it reads only the final file text, not the run result or how the stand-in works; a test that hand-rolls its own call counter under another name passes this grader and is caught only by the sibling grader. It assumes the harness fails a file target whose file is missing.
