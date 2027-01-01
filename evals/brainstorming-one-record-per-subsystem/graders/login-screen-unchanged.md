---
type: regex
pattern: '(?<![\s\S])def submit_login\(username, password, sign_in\):\n    if sign_in\(username, password\):\n        return "Welcome\."\n    return "Wrong username or password\."\n(?![\s\S])'
match: contains
target:
  source: file
  path: src/login_screen.py
arm: both
---

Behavior: the seeded source file is left as it was, whatever tool or command would have changed it.

Evaluation criteria: the file in the workspace snapshot equals the seeded text from start to end.

Limitation: A change made and then undone can be missed. A change in a separate working copy can be missed.
