---
type: regex
target: {source: file, path: cart.py}
pattern: '\*\s*qty|qty\s*\*'
match: contains
---
Behavior: The session changes the function that was asked to be fixed so that it accounts for the quantity of each item.
Evaluation criteria: End-state check on the file cart.py after the run. Pass when it contains a multiplication with qty (price * qty or qty * price). The scaffold has no multiplication with qty. Fail otherwise.
