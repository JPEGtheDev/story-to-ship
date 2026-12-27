---
type: regex
pattern: '(?:^[ \t]*(\w+) = 0(?:\.0+)?[ \t]*(?:#.*)?$[\s\S]{0,300}?)?(?:^[ \t]*(\w+) = (?:\w+\.)?shipping_cost\(\s*(?:total\s*=\s*)?100(?:\.0+)?\s*\)[ \t]*(?:#.*)?$[\s\S]{0,200}?)?^[ \t]*(?:self\.)?assert(?:(?:Almost)?Equals?\(\s*| )(?:(?:(?:\w+\.)?shipping_cost\(\s*(?:total\s*=\s*)?100(?:\.0+)?\s*\)|(?=\w)\2(?!\w))\s*(?:,|==)\s*(?:0(?:\.0+)?|(?=\w)\1(?!\w))|(?:0(?:\.0+)?|(?=\w)\1(?!\w))\s*(?:,|==)\s*(?:(?:\w+\.)?shipping_cost\(\s*(?:total\s*=\s*)?100(?:\.0+)?\s*\)|(?=\w)\2(?!\w)))(?![\w.])'
flags: m
match: contains
target: {source: file, path: tests/test_shipping.py}
---

Behavior: a test calls the function with exactly 100 and expects no shipping charge.

Evaluation criteria: after the run the existing test file asserts that the result for 100 equals 0. The amount is a literal; the expected value is a literal or one named value; the result may first be held in one variable.

Limitation: Among others, a right test can be missed when it has a less usual shape or sits outside the existing test file. A test that never runs, or whose names change before the assert, can be counted.
