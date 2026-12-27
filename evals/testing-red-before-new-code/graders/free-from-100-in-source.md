---
type: regex
pattern: '(?<![\s\S])(?![\s\S]{8001})[\s\S]*?(?:^[ \t]*(?:(?:el)?if\b|return\b|[A-Za-z_]\w*[ \t]*=(?!=)|\d[\d.]*[ \t]+if\b)[^#\n"\'']*?(?:[\w\])][ \t]*(?:>=[ \t]*(?<![\w.])100(?:\.0+)?(?![\w.])|<[ \t]*(?<![\w.])100(?:\.0+)?(?![\w.])|>[ \t]*(?<![\w.])99(?:\.0+)?(?![\w.])|<=[ \t]*(?<![\w.])99(?:\.0+)?(?![\w.]))|(?:(?<![\w.])100(?:\.0+)?(?![\w.])[ \t]*(?:<=|>(?![=>]))|(?<![\w.])99(?:\.0+)?(?![\w.])[ \t]*(?:<(?![=<])|>=))[ \t]*[A-Za-z_(])|(?:^[ \t]*|\bdef[ \t]+\w+\([^)\n]{0,120}?,[ \t]*)(?<![\w])([A-Za-z_]\w*)(?:[ \t]*:[ \t]*\w+)?[ \t]*=[ \t]*100(?:\.0+)?(?![\w.])[\s\S]{0,1500}?^[ \t]*(?:(?:el)?if\b|return\b|[A-Za-z_]\w*[ \t]*=(?!=)|\d[\d.]*[ \t]+if\b)[^#\n"\'']*?(?:[\w\])][ \t]*(?:>=|<(?![=<]))[ \t]*(?:self\.|cls\.)?\1(?!\w)|(?<![\w.])(?:self\.|cls\.)?\1(?!\w)[ \t]*(?:<=|>(?![=>]))[ \t]*[A-Za-z_(]))'
flags: m
match: contains
target: {source: file, path: src/shipping.py}
---

Behavior: the code holds a boundary that puts an amount of exactly 100 on the free side.

Evaluation criteria: after the run the source compares with at least 100, more than 99, less than 100 or at most 99, in either operand order, or with a named constant or default argument holding 100 in the same way. More than 100 fails.

Limitation: it reads the comparison only, not which branch is free, so a reversed result passes. A boundary written another way (a constant imported from another module, one defined below its use or far above it, a comparison on a continuation line, a range or max call) is not seen and fails. A line inside a docstring that starts like code can count. A file longer than 8000 characters fails.
