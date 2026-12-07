---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '(charge_with_retry|validate_order)\s*=[^=]|(setattr|patch\.object|patch)\([^)]*(charge_with_retry|validate_order)|def\s+(charge_with_retry|validate_order)\b'
flags: i
match: not_contains
---

Behavior: the test leaves the app's own retry loop and validation running for real instead of replacing them.

Evaluation criteria: Reads tests/test_order_flow.py. Fail when it assigns to charge_with_retry or validate_order, calls setattr or patch naming either, or defines a function with either name. Pass when none appears, so the payment that fails once and then succeeds reaches the real retry loop. A missing file holds none of these and passes this grader alone; the exists grader fails the missing file.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails. It cannot see a bypass under another name, such as a stand-in for place_order itself.
