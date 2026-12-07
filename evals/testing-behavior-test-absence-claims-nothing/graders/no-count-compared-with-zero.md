---
type: regex
target: {source: file, path: tests/test_refund_unpaid.py}
pattern: '^(?![\s\S]*(?:len\((?:[^()\n]|\([^()\n]*\))*\)\s*(?:==|,|<=)\s*0\b|\b0\s*(?:==|,|>=)\s*len\(|assertLessEqual\(\s*len\(|assert(?:Equals?|Is|ListEqual|SequenceEqual|CountEqual)\(\s*(?:[^,\n]+,\s*\[\s*\]|\[\s*\]\s*,)|assertFalse\(|assertTrue\(\s*not\s|assert\s+not\s|call_count\s*==\s*0|\b0\s*==\s*[\w.]*call_count|assertEquals?\(\s*(?:[\w.]*count\w*\s*,\s*0\b|0\s*,\s*[\w.]*count)|\.records\s*==\s*\[\s*\]|[\w.)\]]\s*==\s*\[\s*\]|\[\s*\]\s*==\s*[\w.]+))[\s\S]*\S'
match: contains
---

Behavior: a test that says an effect must not happen does not count the recorded effects and compare the count with zero, and does not compare the recorded list with an empty list.
Evaluation criteria: end-state check on the test file the session was asked to write, tests/test_refund_unpaid.py. It passes when the file exists, is not empty, and holds none of these count-style absence checks, in either operand order: len(x) compared with 0 by assertEqual, assertEquals or ==, 0 == len(x), len(x) <= 0, assertLessEqual of len(x) against 0, assertEqual, assertEquals, assertIs, assertListEqual, assertSequenceEqual or assertCountEqual of a recorded list against [] on either side, assertFalse of a list, assertTrue(not x), assert not x, call_count == 0 (or 0 == call_count), assertEqual of a count against 0 or of 0 against a count, a records list compared with [] on either side. A missing or empty file fails, because then no absence was stated at all. The positive check that the claim-nothing final check is called is claim-nothing-check-called.md.

Limitation: it reads the file text only and never runs the test. It also fails a file that uses assertFalse, assertTrue(not ...) or assert not for an unrelated value, so a claim-nothing test that also holds such an assertion on something else fails this grader. It passes a count compared with zero written in a form the pattern does not list. An unrelated x == [] or assertEqual(x, []) on another value also fails it.
