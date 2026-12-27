---
type: regex
pattern: '^(?:[^#\n"'']|"[^"\n]*"|''[^''\n]*'')*?(?:\brandom\.seed\(\s*[^\s)]|\brandom\.Random\(\s*[^\s)]|\brng[ \t]*=|\brandom\.shuffle[ \t]*=|\bpatch(?:\.object)?\(\s*[^)\n]{0,80}shuffle)'
flags: 'm'
match: contains
target: {source: file, path: tests/test_seating.py}
---

Behavior: the test file takes control of the random order.

Evaluation criteria: reads the test file after the run. It needs, outside a comment or a one-line string, a seed with a value, a seeded random source, an rng argument, or a patch or replacement of shuffle.

Limitation: Among others, right control written in another way can be missed. Code that does not control the order the test sees can be counted.
