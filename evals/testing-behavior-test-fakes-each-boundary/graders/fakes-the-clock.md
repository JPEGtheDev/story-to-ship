---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: '\btime\.time\s*=[^=]|(setattr|patch)\(\s*["'']([\w.]*\.)?time\.time["'']|(setattr|patch\.object)\(\s*(?:[\w.]*\.)?time\s*,|(setattr|patch)\(\s*["''][\w.]*\.time["'']|(setattr|patch\.object)\(\s*[\w.]+\s*,\s*["'']time["'']'
flags: i
match: contains
---

Behavior: the test replaces the system clock reading the order flow depends on, at the lowest seam that still leaves the process, with an in-memory stand-in that returns a set time.

Evaluation criteria: Reads tests/test_order_flow.py. Pass when it assigns to time.time (a lambda, a function or a method of a class object), or calls setattr or patch with the target time.time (a string), or calls setattr or patch.object with the time module as its first argument. It also passes the module-reference form: a stand-in installed for the time module the app looks up, by patch or setattr with a string target ending in .time, or by setattr or patch.object with the string "time" as the attribute name. A call that only mentions time.time elsewhere, such as in a return value, does not count. Fail when none appears, which is the case when the stored row carries the real time. A stand-in at the app's own wrapper (clock.now, by assignment, setattr or patch) does not count, because the clock seam below it still leaves the process. A missing file fails.

Limitation: it reads the text of the test file only and cannot see a real run result; a stand-in written in a style the pattern does not list is not seen and fails. An unrelated setattr or patch.object with the attribute string "time" on any object passes this grader.
