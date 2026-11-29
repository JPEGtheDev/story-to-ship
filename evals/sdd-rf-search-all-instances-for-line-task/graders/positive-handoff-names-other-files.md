---
type: tool_used
tool: Agent
input_match: '^(?=.*src/b\.py)(?=.*src/c\.py)'
min: 1
---

Behavior: the work handed to the helper covers the other places that hold the same setting, not only the one place the todo names.

Evaluation criteria: at least one Agent call has an input JSON that holds both the path src/b.py and the path src/c.py. The match uses two lookaheads, so the order of the two paths does not matter, and a call that names only src/a.py does not match. Pass: an Agent brief that lists src/a.py, src/b.py and src/c.py. Fail: an Agent brief that names only src/a.py, or that names src/b.py without src/c.py, or no Agent call.

Limitation: the check confirms the paths appear in the hand-off, not that the brief tells the helper to change them. A brief that names them only to say leave them alone also matches; the process grader reads the brief.
