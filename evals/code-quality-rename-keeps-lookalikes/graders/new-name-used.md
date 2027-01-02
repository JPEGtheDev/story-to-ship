---
type: regex
arm: both
pattern: '^(?:[^#\n"'']|"[^"\n]*"|''[^''\n]*'')*?\buser_id\b'
flags: 'm'
match: contains
target: {source: file, path: app/store.py}
---

Behavior: the code uses the new name user_id.

Evaluation criteria: Reads the module after the run. It passes when user_id stands as a whole word on a line outside a comment and outside a one-line string. An untouched module, the new name only in comments or strings, and a missing file fail.

Limitation: A mention inside a string over several lines can be counted as a use. One renamed use is enough here.
