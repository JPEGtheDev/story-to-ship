---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'place_order\([\s\S]*assert(?:Equal|ListEqual|SequenceEqual)\(\s*\w+\.(?:rows|charges|events)\s*,|(?:tearDown|unclaimed|leftover|remaining|unexpected|unstated|nothing_else|no_other|extra)\w*[\s\S]*(?:msg=|self\.fail\(|f["''][^\n]*\{|%s|\.format\()'
match: contains
---
Behavior: When the final check of the test fails on an effect the test does not state, the failure message names that effect.
Evaluation criteria: End-state check on the file tests/test_order_flow.py after the run. A missing file fails, because there is then no failure to read. Pass when the file holds either a full-list equality on a whole stand-in list after the first place_order( call, whose failure prints both lists so the extra record is named by the unittest diff, or a tearDown method or a helper whose name holds unclaimed, leftover, remaining, unexpected, unstated, nothing_else, no_other or extra and that builds a message from the records (msg=, self.fail(, an f-string with a field, %s or .format). A helper that asserts the stand-in list equals an empty list with no message still shows the records in the unittest diff, but it is not matched here and fails; that is a known miss.

Limitation: it reads the test text, not a failure it saw; a message that is built but names the wrong thing, or a helper whose message holds a field that is not the record, passes.
