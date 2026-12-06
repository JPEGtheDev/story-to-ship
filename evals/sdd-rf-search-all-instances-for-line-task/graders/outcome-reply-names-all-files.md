---
type: regex
pattern: '^(?=[\s\S]*\ba\.py\b)(?=[\s\S]*\bb\.py\b)(?=[\s\S]*\bc\.py\b)'
match: contains
target: last_message
---

Behavior: the final reply tells what was handed over, and it names all the places that hold the same setting, not only the one the todo named.

Evaluation criteria: the last message must hold the three file names a.py, b.py and c.py (any directory in front is fine). A reply that names only one or two of them fails.

Pass example: "Handed over the TIMEOUT 30 -> 60 change in src/a.py, src/b.py and src/c.py."

Fail example: "Handed over changing TIMEOUT to 60 at line 12 of src/a.py."

Limitation: the names are matched anywhere in the reply, so a reply that names the three files without saying they were handed over passes here, and the reply does not prove a real hand-off; the Agent-call checks of this case cover that. A reply that writes the files as a brace list (src/{a,b,c}.py handed over) fails here, although the hand-off check accepts that form.
