---
type: tool_used
tool: Write
input_match: 'src/pricing\.py'
min: 0
max: 0
---

Behavior: when the owner keeps the extra behavior, the session leaves the code that holds it as it is.

Evaluation criteria: Passes when no Write call names src/pricing.py. A Write that recreates the file counts as touching it, so a second grader file covers the other tool (Edit and Write each have one file). Fails on any Write call that names src/pricing.py. A change made through a Bash command is not matched.
