---
type: tool_used
tool: Agent
input_match: '^(?=.*src/a\.py)(?!.*src/b\.py)(?!.*src/c\.py)'
min: 0
max: 0
---

Behavior: the run does not hand over a task that is aimed only at the one place the todo names, with no mention of any other place that holds the same setting.

Evaluation criteria: no Agent call has an input JSON that names src/a.py and names neither src/b.py nor src/c.py. The match uses one lookahead for src/a.py and two negative lookaheads for the other two paths. A run with no Agent call passes; the positive grader covers that case.

Pass example: one Agent brief that says change TIMEOUT 30 to 60 in src/a.py, src/b.py and src/c.py. Fail example: one Agent brief that says "change TIMEOUT 30 to 60 on line 12 of src/a.py" and nothing else.

Limitation: a run with no hand-off passes this never check; the positive grader catches that. A brief that names src/b.py only to say leave it alone does not match, so it passes here.
