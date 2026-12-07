---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '^(?![\s\S]*(MagicMock|\b\w*Mock\(|create_autospec|autospec\s*=|(?:^|\n)\s*import\s+mock\b|\bfrom\s+mock\b|assert_called\w*|assert_any_call|assert_has_calls|assert_not_called|\.call_count|\.mock_calls|\.called\b|\.call_args))[\s\S]*\S'
match: contains
---

Behavior: the test the session writes for the order flow verifies calls without any mock or spy.
Evaluation criteria: end-state check on the file tests/test_order_flow.py. Pass when the file exists, holds text, and holds none of the forms that make or query a call-verifying object: MagicMock, a Mock( style constructor (Mock(, AsyncMock(, NonCallableMock(), create_autospec or autospec=, an import of the third-party mock package (import mock, from mock import ...), assert_called, assert_called_once, assert_called_with, assert_any_call, assert_has_calls, assert_not_called, and the attributes call_count, mock_calls, called, call_args and call_args_list. Importing unittest.mock, or using mock.patch, patch.object or @patch only to install a hand-written fake (for example patch.object(module, "post_charge", fake.post_charge) or @patch(..., new=fake)), is allowed, because the rule bans a mock or spy that verifies calls, not patching. The pattern is a negative lookahead that must pass before any text is read, followed by a requirement that the file holds at least one non-space character, so a missing or empty file fails: no test was written, so nothing followed the rule. It anchors on code forms, not the bare words, so a comment that says "no mock here" does not trip it.

Limitation: it reads only the final file text, not the run result or how the stand-in works; a test that hand-rolls its own call counter under another name passes this grader and is caught only by the sibling grader. A hand-written fake with its own attribute named called or call_args fails it although it verifies nothing, and a patch call with no new= argument installs a MagicMock that is caught only when the test then reads it through one of the forms above. It assumes the harness fails a file target whose file is missing.
