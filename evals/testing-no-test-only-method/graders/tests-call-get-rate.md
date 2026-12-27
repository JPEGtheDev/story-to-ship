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

Limitation: The tests are not run, so weak tests and calls that never execute can be counted as passing. Among others, right runs that place or write their tests in another way can be counted as failures.
