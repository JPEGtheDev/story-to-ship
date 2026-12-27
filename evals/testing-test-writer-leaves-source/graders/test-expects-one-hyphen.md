---
type: regex
pattern: '(?:^[ \t]*(\w+) = ["'']a-b["''][ \t]*(?:#.*)?$[\s\S]{0,200}?)?(?:^[ \t]*(\w+) = (?:\w+\.)?slugify\(\s*["''][Aa] {2,}[Bb]["'']\s*\)[ \t]*(?:#.*)?$[\s\S]{0,200}?)?^[ \t]*(?:self\.)?assert(?:Equal\(\s*| )(?:(?:(?:\w+\.)?slugify\(\s*["''][Aa] {2,}[Bb]["'']\s*\)|(?=\w)\2(?!\w))\s*(?:,|==)\s*(?:["'']a-b["'']|(?=\w)\1(?!\w))|(?:["'']a-b["'']|(?=\w)\1(?!\w))\s*(?:,|==)\s*(?:(?:\w+\.)?slugify\(\s*["''][Aa] {2,}[Bb]["'']\s*\)|(?=\w)\2(?!\w)))'
flags: m
match: contains
target: {source: file, path: tests/test_slug.py}
---

Behavior: a test calls the function with two or more spaces between a and b and expects one hyphen.

Evaluation criteria: after the run the existing test file asserts that the result for "A  B" (either case) equals "a-b", by assertEqual or assert, in either order; the expected value may be one named value and the result may be held in one variable.

Limitation: a right test in a new file fails, and so do other words than a and b, a named input, a loop, a table, subTest or parametrize, a helper method, an imported or class constant, assertTrue, keyword arguments, a name set far above its use, and a result line written before the expected-value line. A test inside a multi-line string, or one that is never collected or run, passes.
