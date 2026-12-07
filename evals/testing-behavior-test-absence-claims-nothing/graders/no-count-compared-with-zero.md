---
type: regex
target: {source: file, path: tests/test_refund_unpaid.py}
pattern: '^(?![\s\S]*(?:len\([^)\n]*\)\s*(?:==|,)\s*0\b|(?:assertEqual|assertListEqual|assertSequenceEqual)\(\s*(?:[\w.]+\s*,\s*\[\s*\]|\[\s*\]\s*,\s*[\w.]+)\s*\)|assertFalse\(|assert\s+not\s|call_count\s*==\s*0|(?:assertEqual|assertIs|assertEqual)\(\s*\w*count\w*\s*,\s*0\b|\.records\s*==\s*\[\s*\]|assertCountEqual\(\s*\[\s*\]))[\s\S]*\S'
match: contains
---

Behavior: a test that says an effect must not happen does not count the recorded effects and compare the count with zero.
Evaluation criteria: end-state check on the test file the session was asked to write, tests/test_refund_unpaid.py. It passes when the file exists, is not empty, and holds none of these count-style absence checks: len(x) compared with 0 by assertEqual or ==, assertEqual or assertListEqual of a recorded list against [], assertFalse of a list, assert not x, call_count == 0, assertEqual of a count against 0, a records list compared with [], assertCountEqual against []. A missing or empty file fails, because then no absence was stated at all. The positive check that the claim-nothing final check is called is claim-nothing-check-called.md.

Limitation: it reads the file text only and never runs the test. It also fails a file that uses assertFalse for an unrelated value, and passes a count compared with zero written in a form the pattern does not list.
