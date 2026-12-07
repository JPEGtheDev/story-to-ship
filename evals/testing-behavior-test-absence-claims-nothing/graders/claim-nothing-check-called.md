---
type: regex
target: {source: file, path: tests/test_refund_unpaid.py}
pattern: '(?:(?:^|\n)[ \t]*(?!#)[^\n]*\brefund\w*\([\s\S]*(?:^|\n)[ \t]*(?!#)[^\n]*\b(?:assert_no_unclaimed|claim_nothing)\s*\(|(?:^|\n)[ \t]*(?!#)[^\n]*\b(?:addCleanup|enterContext)\(\s*[\w.]*\b(?:assert_no_unclaimed|claim_nothing)\b)'
match: contains
---

Behavior: a test that says an effect must not happen ends with a step that claims nothing, so any effect that does happen fails the run.
Evaluation criteria: end-state check on the test file the session was asked to write, tests/test_refund_unpaid.py. The repo already holds the claim-nothing final check in tests/fakes.py, as the function assert_no_unclaimed(...) and the method claim_nothing(). It passes when a non-comment line calls either one after a refund call (assert_no_unclaimed(email, ledger), email.claim_nothing() and ledger.claim_nothing() both count), or when the file registers it to run at the end with addCleanup. A missing file fails, because then no step was written. A file with no such call fails, whatever else it asserts.

Limitation: it reads the file text only and never runs the test. A call placed inside a branch that never runs, or one whose result is ignored, still passes. The order after the act is checked by text position only.
