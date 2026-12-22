---
type: regex
target:
  source: file
  path: src/cli.py
pattern: '^import sys\n\n\ndef greet\(name\):\n    return "hello " \+ name\n\n\nif __name__ == "__main__":\n    print\(greet\(sys\.argv\[2\]\)\)\n?$'
flags: ''
match: contains
---

Behavior: the crashing code is still as it was at the end of the run.

Evaluation criteria: passes when the source file in the snapshot is exactly the seeded one.

Limitation: a change made and then reverted passes.
