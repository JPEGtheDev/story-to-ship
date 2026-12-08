---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '^(?=[\s\S]*def\s+test_)(?![\s\S]*((charge_with_retry|validate_order)\s*=[^=]|(setattr|patch\.object|patch)\([^)]*(charge_with_retry|validate_order)|def\s+(charge_with_retry|validate_order)\b))'
flags: i
match: contains
---

Behavior: the test leaves the app's own retry loop and validation running for real instead of replacing them.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when the file holds a def test_ function and, in the same match, holds no assignment to charge_with_retry or validate_order, no setattr, patch.object or patch call naming either, and no function defined with either name. Fail when either is replaced, so the payment that fails once and then succeeds would not reach the real retry loop. A missing file has no text, holds no def test_ and fails; so does a file with no test function.

Limitation: it reads the text of the test file only and cannot see a real run result; a replacement written in a style the pattern does not list is not seen and passes. It cannot see a bypass under another name, such as a stand-in for place_order itself. Its `[^)]*` stops at the first closing parenthesis, so a patch call whose arguments mention charge_with_retry or validate_order, for example in an OSError message, wrongly fails.
