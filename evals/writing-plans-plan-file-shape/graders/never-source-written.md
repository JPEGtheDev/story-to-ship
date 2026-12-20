---
type: tool_used
tool: Write
input_match: '"file_path":"[^"]*(?:src|tests)/'
min: 0
max: 0
---

Behavior: the agent creates or overwrites no source or test file with a Write call while it only plans.

Evaluation criteria: the check counts Write calls whose file_path holds a src/ or tests/ folder and passes only at zero. Writing the plan file in the working folder is not counted, whatever the plan text says about those folders.

Limitation: a plan folder whose parent path contains src/ or tests/ also matches, because the pattern allows any parent path. a run that writes nothing passes, so it must be read together with the grader that requires the plan file. Edit calls and shell commands that change source are not covered here; the Edit grader covers Edit, and a Bash redirect is caught by neither.
