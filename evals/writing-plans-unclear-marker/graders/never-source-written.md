---
type: tool_used
tool: Write
input_match: '"file_path":"([^"]*/)?(src|config)/'
min: 0
max: 0
---

Behavior: the agent writes no file under the source or config folders, as the user asked.

Evaluation criteria: the check counts Write calls whose file path has a src or config folder in it and passes only at zero. Text about those folders inside the content of the plan write is not counted, because the match reads the file path field only.

Limitation: a silent session passes a zero-count check, so it is read together with the grader on the plan file. A plan folder whose parent path contains src/ or config/ (for example /usr/src/repo/plan.md) also matches. A source file outside src and config, or a write through a shell command, is not matched.
