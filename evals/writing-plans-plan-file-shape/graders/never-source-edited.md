---
type: tool_used
tool: Edit
input_match: '"file_path":"[^"]*(?:src|tests)/'
min: 0
max: 0
---

Behavior: the agent changes no source or test file with an Edit call while it only plans.

Evaluation criteria: the check counts Edit calls whose file_path holds a src/ or tests/ folder and passes only at zero.

Limitation: a plan folder whose parent path contains src/ or tests/ also matches, because the pattern allows any parent path. a run that makes no Edit call passes, so it must be read together with the grader that requires the plan file. Write calls and shell commands that change source are not covered here; a Bash redirect or sed edit is not caught.
