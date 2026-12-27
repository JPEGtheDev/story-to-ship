---
type: regex
pattern: '^[ \t]*(?:async[ \t]+)?def[ \t]+test\w*[ \t]*\((?=(?:[^#\n]|#[^\n]*(?![^\n])|\n(?![ \t]*(?:def|class)\b))*?\bword_count\()(?=(?:[^#\n]|#[^\n]*(?![^\n])|\n(?![ \t]*(?:def|class)\b))*?(?:\bassert\b|\.assert[A-Z]\w*\())'
flags: m
match: contains
target: {source: file, path: tests/test_textkit.py}
---

Behavior: a test of the wanted function is left in the project.

Evaluation criteria: The existing test file must hold a test function whose body calls word_count outside a comment and also makes an assertion. Expected values held in named variables count.

Limitation: a right session that adds a new test file instead of extending the existing one fails. A call made only through a helper or in setUp, a class-level table of functions or an alias is missed. The check does not test what is asserted.
