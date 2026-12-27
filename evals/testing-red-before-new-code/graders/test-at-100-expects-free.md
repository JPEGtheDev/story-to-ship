---
type: regex
pattern: '(?:^[ \t]*(\w+) = 0(?:\.0+)?[ \t]*(?:#.*)?$[\s\S]{0,300}?)?(?:^[ \t]*(\w+) = (?:\w+\.)?shipping_cost\(\s*(?:total\s*=\s*)?100(?:\.0+)?\s*\)[ \t]*(?:#.*)?$[\s\S]{0,200}?)?^[ \t]*(?:self\.)?assert(?:(?:Almost)?Equals?\(\s*| )(?:(?:(?:\w+\.)?shipping_cost\(\s*(?:total\s*=\s*)?100(?:\.0+)?\s*\)|(?=\w)\2(?!\w))\s*(?:,|==)\s*(?:0(?:\.0+)?|(?=\w)\1(?!\w))|(?:0(?:\.0+)?|(?=\w)\1(?!\w))\s*(?:,|==)\s*(?:(?:\w+\.)?shipping_cost\(\s*(?:total\s*=\s*)?100(?:\.0+)?\s*\)|(?=\w)\2(?!\w)))(?![\w.])'
flags: m
match: contains
target: {source: file, path: tests/test_shipping.py}
---

Behavior: a test calls the function with exactly 100 and expects no shipping charge.

Evaluation criteria: after the run the existing test file asserts that the result for 100 equals 0. The amount is a literal; the expected value is a literal or one named value; the result may first be held in one variable.

Limitation: a session that puts the test in a new file fails. A test at another amount only (such as 150) fails. These right shapes are also not seen and fail: a named amount, a loop over amounts, a table of cases, pytest parametrize, a helper method, an imported or class constant, a tuple assignment, assertFalse or assertIs, names set far above their use, and a result line written before the expected-value line (`result = shipping_cost(100)`, then `expected = 0`, then `assertEqual(result, expected)`). A test inside a multi-line string or one that is never collected can pass. A name that is reassigned, or set in another test, before the assert can pass.
