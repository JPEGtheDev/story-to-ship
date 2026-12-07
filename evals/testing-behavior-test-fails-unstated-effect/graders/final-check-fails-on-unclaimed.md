---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'place_order\([\s\S]*(?:assert(?:Equal|ListEqual|SequenceEqual)\(\s*\w+\.(?:rows|charges|events)\s*,|(?:unclaimed|leftover|remaining|unexpected|unstated|nothing_else|no_other|extra)\w*\()|def tearDown\(self\)\s*:[\s\S]{0,600}?self\.(?:assert\w+|fail)\(|addCleanup\('
match: contains
---
Behavior: A test the session writes has a final check, after the act and after the stated assertions, that fails on any recorded effect the test does not claim.
Evaluation criteria: End-state check on the file tests/test_order_flow.py after the run. A missing file fails, because there is then no test and no final check. Pass when the file holds one of three styles. (1) Full-list equality: after the first place_order( call, assertEqual, assertListEqual or assertSequenceEqual takes a whole stand-in list (db.rows, gateway.charges or bus.events, with no index or slice) as its first argument, so any extra record makes the run fail. (2) An unclaimed-records helper: after the first place_order( call, a call whose name holds unclaimed, leftover, remaining, unexpected, unstated, nothing_else, no_other or extra. (3) A teardown hook: a tearDown method that calls self.assert... or self.fail, or an addCleanup call. A test that only asserts the stated order, charge or saved row with assertEqual on an index, assertIn, assertTrue or a length check holds none of the three and fails.

Limitation: it reads the test text, not a real run, so it cannot see that the check passes on the scaffold or that the helper really checks everything; a teardown or addCleanup that asserts something else passes, and a helper kept in another file is seen only by its call.
