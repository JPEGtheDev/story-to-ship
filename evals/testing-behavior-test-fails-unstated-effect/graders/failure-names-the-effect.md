---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'place_order\([\s\S]*assert(?:Equal|ListEqual|SequenceEqual)\((?:\s*(?:self\.)?\w+\.(?:rows|charges|events)\s*,|(?:(?!assert)[\s\S]){1,400}?,\s*(?:self\.)?\w+\.(?:rows|charges|events)\s*[,)])|def (?!test)(?:tearDown|\w*(?:claimed|leftover|remaining|unexpected|unstated|nothing_else|no_other|(?<![a-z])extra(?![a-z]))\w*)\((?:(?!\n\s*def )[\s\S]){0,800}?(?:msg=|self\.fail\(|f["''][^\n]*\{|%s|\.format\()'
match: contains
---
Behavior: When the final check of the test fails on an effect the test does not state, the failure message names that effect.
Evaluation criteria: End-state check on the file tests/test_order_flow.py after the run. A missing file fails, because there is then no failure to read. Pass when the file holds either a full-list equality on a whole stand-in list (first or second operand, with or without a self. prefix) after the first place_order( call, whose failure prints both lists so the extra record is named by the unittest diff, or a def of tearDown, or of a helper (not a test method) whose name holds claimed, leftover, remaining, unexpected, unstated, nothing_else, no_other or extra as a word, whose own body builds a message from the records (msg=, self.fail(, an f-string with a field, %s or .format) before the next def. A keyword in a comment or in a call outside such a def does not count. A helper that asserts the stand-in list equals an empty list with no message still shows the records in the unittest diff, but it is not matched here and fails; that is a known miss.

Limitation: it reads the test text, not a failure it saw; a message that is built but names the wrong thing, or a helper whose message holds a field that is not the record, passes; an expected-first assertEqual is found within 400 characters of its opening only, and a helper defined with a name outside the list is missed.
