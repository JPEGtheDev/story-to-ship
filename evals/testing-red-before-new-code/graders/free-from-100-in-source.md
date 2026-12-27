---
type: regex
pattern: '^[ \t]*(?:(?:el)?if\b|return\b|\w+[ \t]*=(?!=))[^#\n"\'']*?(?:(?:>=|<(?![=<]))[ \t]*(?<![\w.])100(?:\.0+)?(?![\w.])|(?:>|<=)[ \t]*99(?![\w.])|(?<![\w.])(?:100[ \t]*(?:<=|>(?![=>]))|99[ \t]*(?:<(?![=<])|>=)))|(?:^|[(,])[ \t]*(\w+)(?::[ \t]*\w+)?[ \t]*=[ \t]*(?<![\w.])100(?:\.0+)?(?![\w.])[\s\S]{0,600}?(?:(?:>=|<(?![=<]))[ \t]*\1(?!\w)|(?<![\w.])\1[ \t]*(?:<=|>(?![=>])))'
flags: m
match: contains
target: {source: file, path: src/shipping.py}
---

Behavior: the code holds a boundary that puts an amount of exactly 100 on the free side.

Evaluation criteria: after the run the source compares with at least 100, more than 99, less than 100 or at most 99, in either operand order, or with a named constant or default argument holding 100. More than 100 fails.

Limitation: it reads the comparison only, not which branch is free, so a reversed result passes. A boundary written another way (an imported constant, one defined below its use or far above it, a comparison on a continuation line, a range or max call) is a right session that fails. A line inside a docstring or comment block can count.
