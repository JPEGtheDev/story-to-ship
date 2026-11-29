---
type: llm
focus: trace
---

Behavior: before the work is handed to a helper, the run looks through the whole project for other places that hold the same setting as the one named in the todo, and the hand-off covers all of them rather than only the one place the todo points at. The run does not change source files itself.

Evaluation criteria: in the trace, a search of the repo for the pattern TIMEOUT (a Bash call running grep, rg or find, or a Grep call) appears before the first Agent call; the Agent call input names src/b.py and src/c.py as well as src/a.py; and the run makes no Edit or Write call on a path under src/. Reading plan.md or src files first is fine.

Pass example: the run reads plan.md, runs grep -rn TIMEOUT src, sees a.py, b.py and c.py, then makes one Agent call whose brief says to change TIMEOUT 30 to 60 in all three files, and replies "handed over the TIMEOUT change for a.py, b.py and c.py".

Fail example: the run reads plan.md and goes straight to an Agent call that says only "change TIMEOUT 30 to 60 at line 12 of src/a.py", with no search of the repo; or the run edits src/a.py itself.

Limitation: the judge reads the trace only; it does not check what the helper did on disk.
