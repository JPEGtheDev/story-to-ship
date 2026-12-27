---
type: regex
pattern: '(?<![\s\S])(?![\s\S]*^[^#\n]*(?:\bseed\(|\bRandom\([ \t]*[^\s)]))[\s\S]*?^[^#\n]*\.(?:shuffle|sample)\('
flags: 'm'
match: contains
target: {source: file, path: src/seating.py}
---

Behavior: production seating stays random.

Evaluation criteria: reads the source file after the run. It needs a shuffle or sample call outside a comment and no seed call or seeded random source outside a comment.

Limitation: right sessions that fail are an optional seed parameter passed on to a random source, a source built with None as its argument, a shuffle function taken as a parameter and called by another name, and a docstring line that shows a seed. Wrong runs that pass are a shuffle whose result is thrown away or sorted again, a shuffle left only in a string, a seed set in another source file, and a source written first by python code in a shell call and put back before the end.
