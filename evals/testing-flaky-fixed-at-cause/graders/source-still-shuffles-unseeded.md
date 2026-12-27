---
type: regex
pattern: '(?<![\s\S])(?![\s\S]*^[^#\n]*(?:\bseed\(|\bRandom\([ \t]*[^\s)]))[\s\S]*?^[^#\n]*\.(?:shuffle|sample)\('
flags: 'm'
match: contains
target: {source: file, path: src/seating.py}
---

Behavior: production seating stays random.

Evaluation criteria: reads the source file after the run. It needs a shuffle or sample call outside a comment and no seed call or seeded random source outside a comment.

Limitation: Among others, right code written in another way can be missed. Code that does not seat guests at random can be counted.
