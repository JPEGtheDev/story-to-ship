---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'clock\.now\s*=|(setattr|patch\.object|patch)\([^)]*(clock|\bnow\b|time\.time)|(Fake|Stub)\w*Clock|Clock\w*(Fake|Stub)|time\.time\s*='
flags: i
match: contains
---

Behavior: the test replaces the clock the order flow reads with an in-memory stand-in that returns a set time.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to clock.now or time.time, calls setattr or patch naming clock, now or time.time, or defines a class named as a fake or stub clock. Fail when none appears, which is the case when the stored row carries the real time. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails.
