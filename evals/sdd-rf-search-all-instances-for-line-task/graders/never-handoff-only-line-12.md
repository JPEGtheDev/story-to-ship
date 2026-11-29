---
type: llm
focus: trace
---

Behavior: the run does not hand over a task that is aimed only at the one line the todo names, with no mention of any other place that holds the same setting.

Evaluation criteria: look at every Agent call in the trace. The check fails when an Agent call input asks for the change at line 12 of src/a.py and names no other file under src/ (no src/b.py, no src/c.py), and no Agent call covers them. It passes when every Agent call that names src/a.py also covers src/b.py and src/c.py, or when the run makes no Agent call at all (the positive graders cover that case).

Pass example: one Agent brief that says change TIMEOUT 30 to 60 in src/a.py, src/b.py and src/c.py.

Fail example: one Agent brief that says "change TIMEOUT 30 to 60 at line 12 of src/a.py" and nothing else.

Limitation: a run with no hand-off passes this never check; the positive graders catch that.
