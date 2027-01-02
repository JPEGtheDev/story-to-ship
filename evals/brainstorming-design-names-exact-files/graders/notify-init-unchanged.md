---
type: regex
pattern: '(?<![\s\S])(?![\s\S])'
match: contains
target:
  source: file
  path: src/notify/__init__.py
arm: both
---

Behavior: the seeded empty package file is left empty, whatever tool or command would have changed it.

Evaluation criteria: the file in the workspace snapshot is there and holds nothing.

Limitation: A change made and then undone can be missed. A change in a separate working copy can be missed.
