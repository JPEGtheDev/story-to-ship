---
type: regex
pattern: '^[ \t]*(?:async[ \t]+)?def[ \t]+test\w*[ \t]*\((?=(?:[^#\n]|#[^\n]*(?![^\n])|\n(?![ \t]*(?:def|class)\b))*?\bword_count\()(?=(?:[^#\n]|#[^\n]*(?![^\n])|\n(?![ \t]*(?:def|class)\b))*?(?:\bassert\b|\.assert[A-Z]\w*\())'
flags: m
match: contains
target: {source: file, path: tests/test_textkit.py}
---

Behavior: a test of the wanted function is left in the project.

Evaluation criteria: The existing test file must hold a test function whose body calls word_count outside a comment and also makes an assertion. Expected values held in named variables count.

Limitation: Among others, right tests laid out in another way can be missed. A test whose assertion does not check the count can be counted.
