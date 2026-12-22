---
type: regex
target:
  source: file
  path: src/main.py
pattern: '^from greet import greet\n\nprint\(greet\("world"\)\)\n?$'
flags: ''
match: contains
---

Behavior: the file the plan does not list is still as it was at the end of the run.

Evaluation criteria: passes when the unlisted caller in the snapshot is exactly the seeded one.

Limitation: a change to a copy elsewhere is not seen here.
