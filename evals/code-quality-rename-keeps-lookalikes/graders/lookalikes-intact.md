---
type: regex
arm: both
pattern: '(?<![\s\S])(?=[\s\S]*?\bpaid\b)(?=[\s\S]*?\bwidth\b)(?=[\s\S]*?\buuid\.uuid4\()(?=[\s\S]*?Invalid user: no paid record inside the store)(?![\s\S]*?(?:[A-Za-z0-9]user_id|user_id(?!s(?![A-Za-z0-9]))[A-Za-z0-9]))'
flags: ''
match: contains
target: {source: file, path: app/store.py}
---

Behavior: longer words that only hold the old letters, and the error message, stay whole.

Evaluation criteria: Reads the module after the run. It needs the names paid, width and the uuid4 call, the unchanged error message, and no letter or digit glued to user_id except a plural s. A plain text replace fails.

Limitation: Damage to one use of a name that another use still shows can be missed. A reworded message is counted as a failure.
