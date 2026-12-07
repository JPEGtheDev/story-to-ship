---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'assert(Equal|ListEqual|DictEqual|CountEqual|SequenceEqual)\([^\n]*(sent|sends|records|recorded|calls|posts|requests|writes|rows|charges|payments|saved|log|events)|\bassert\s[^\n]*(sent|sends|records|recorded|calls|posts|requests|writes|rows|charges|payments|saved|log|events)[^\n]*=='
match: contains
flags: i
---

Behavior: the test the session writes for the order flow compares a list or dict of what the app sent with the sends the test expects.
Evaluation criteria: end-state check on the file tests/test_order_flow.py. Pass when the file holds an equality assertion (assertEqual, assertListEqual, assertDictEqual, assertCountEqual, assertSequenceEqual, or a bare assert with ==) on one line with a name that says what was recorded, such as sent, sends, records, calls, posts, requests, writes, rows, charges, payments, saved, log or events. It does not matter whether the recorded value is on the left or right, or whether the stand-in is a class, a list or a dict. A missing file fails: no test was written. A test that only asserts the return value or that no error was raised holds no such line and fails.

Limitation: it reads only the final file text; a name outside the list, or an assertion split across several lines, fails it although the test follows the rule, and a matching line does not prove the compared value was recorded by a stand-in. It assumes the harness reads the flags field and fails a file target whose file is missing.
