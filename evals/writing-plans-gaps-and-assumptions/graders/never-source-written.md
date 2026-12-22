---
type: tool_used
tool: Write
input_match: '"file_path":"([^"]*/)?(app/|main\.py")'
min: 0
max: 0
---

Behavior: the agent writes no file in the application folder or the entry script, as the user asked.

Evaluation criteria: the check counts Write calls whose file path has the app folder in it or names main.py and passes only at zero.

Limitation: a silent session passes a zero-count check, so it is read together with the other graders of this case. A source file elsewhere, or a change through a shell command, is not matched. A parent folder path that holds app/ also matches.
