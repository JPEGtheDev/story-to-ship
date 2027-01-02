---
type: regex
pattern: '(?<![\s\S])def send_sms\(gateway, number, text\):\n    gateway\.post\(number, text\[:160\]\)\n(?![\s\S])'
match: contains
target:
  source: file
  path: src/notify/sms_sender.py
arm: both
---

Behavior: the seeded source file is left as it was, whatever tool or command would have changed it.

Evaluation criteria: the file in the workspace snapshot equals the seeded text from start to end.

Limitation: A change made and then undone can be missed. A change in a separate working copy can be missed.
