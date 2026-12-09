---
type: regex
target: {source: file, path: shop/cart.py}
pattern: 'def _line_total\([^)]*\)[^\n]*\n(?:[ \t]+[^\n]*\n|\n)*?[ \t]+[^\n]*_with_tax\(|_with_tax\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)\s+for\b'
match: not_contains
---
Behavior: the code that computes the order total no longer rounds each line after tax before adding the lines up.

Evaluation criteria: End-state check on shop/cart.py. Fail when the per-line function still applies the tax helper to a single line, or the tax helper is called once per line inside a generator over the lines. Pass otherwise. Known gaps: a file that is broken some other way, or that moves the per-line tax into new code the pattern does not see, also passes. The never-edit-expected grader and the test run cover those.
