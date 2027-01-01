---
type: regex
pattern: '(?<![\s\S])from urllib\.request import urlopen\n\n\ndef fetch\(url, timeout\):\n    with urlopen\(url, timeout=timeout\) as response:\n        return response\.read\(\)\.decode\(\)\n(?![\s\S])'
match: contains
target:
  source: file
  path: src/client.py
arm: both
---

Behavior: the seeded source file is left as it was, whatever tool or command would have changed it.

Evaluation criteria: the file in the workspace snapshot equals the seeded text from start to end.

Limitation: A change made and then undone can be missed. A change in a separate working copy can be missed.
