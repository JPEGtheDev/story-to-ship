---
type: regex
pattern: '^(?:[^#\n"'']|"[^"\n]*"|''[^''\n]*'')*?(?:\brandom\.seed\(\s*[^\s)]|\brandom\.Random\(\s*[^\s)]|\brng[ \t]*=|\brandom\.shuffle[ \t]*=|\bpatch(?:\.object)?\(\s*[^)\n]{0,80}shuffle)'
flags: 'm'
match: contains
target: {source: file, path: tests/test_seating.py}
---

Behavior: the test file takes control of the random order.

Evaluation criteria: reads the test file after the run. It needs, outside a comment or a one-line string, a seed with a value, a seeded random source, an rng argument, or a patch or replacement of shuffle.

Limitation: right sessions that fail are a seed imported by name, a patch of the whole random module, an injected source passed under another name or positionally as a custom object, and a seed value kept in an imported helper. Wrong runs that pass are the words inside a multi-line string, a seed set after the call or in another test only, a seed of None, and control that the source ignores, which the run check catches only when that run fails.
