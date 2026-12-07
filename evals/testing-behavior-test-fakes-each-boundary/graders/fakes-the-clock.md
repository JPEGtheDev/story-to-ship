---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'time\.time\s*=[^=]|(setattr|patch\.object|patch)\([^)]*\btime\.time|(setattr|patch\.object)\(\s*time\s*,'
flags: i
match: contains
---

Behavior: the test replaces the system clock reading the order flow depends on, at the lowest seam that still leaves the process, with an in-memory stand-in that returns a set time.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to time.time (a lambda, a function or a method of a class object), or calls setattr, patch.object or patch naming time.time. Fail when none appears, which is the case when the stored row carries the real time. A stand-in at the app's own wrapper (clock.now, by assignment, setattr or patch) does not count, because the clock seam below it still leaves the process. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails.
