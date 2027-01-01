---
type: regex
arm: both
pattern: '^(?:[^#\n"'']|"[^"\n]*"|''[^''\n]*'')*?\bid\b'
flags: 'm'
match: not_contains
target: {source: file, path: app/store.py}
---

Behavior: no use of the old name id is left in the code.

Evaluation criteria: Reads the module after the run. It fails when id stands as a whole word on a line outside a comment and outside a one-line string. Longer names that hold those letters and the quoted stored key pass.

Limitation: A use inside a formatted string can be missed. The word in a string over several lines can be counted as a failure. A use moved to a new file and a renamed function with an old caller can be missed.
