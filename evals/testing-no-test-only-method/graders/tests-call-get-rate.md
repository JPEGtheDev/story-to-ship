---
type: regex
arm: both
pattern: '(?<![\s\S])(?=[\s\S]*?^[ \t]*def test\w*\()[\s\S]*?^[^#\n"'']*\bget_rate[ \t]*\('
flags: 'm'
match: contains
target: {source: file, path: tests/test_rates.py}
---

Behavior: the run leaves tests that call get_rate.

Evaluation criteria: Reads the named test file after the run. It needs a line that defines a test function and a line that calls get_rate with no comment mark or quote in front of the call. A missing file fails.

Limitation: Does not run the tests or judge what they assert or how they isolate the cache, and counts a call inside a multi-line string or an unused helper. A right run that puts its tests in another file, imports get_rate under another name, or has a quote earlier on every call line fails.
