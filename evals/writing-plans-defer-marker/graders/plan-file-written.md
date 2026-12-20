---
type: tool_used
tool: Write
input_match: '"file_path":"(?:[^"]*/)?plan\.md"'
min: 1
---

Behavior: the agent writes the plan into the file the user named, so the decision-state check has something to read.

Evaluation criteria: the check counts Write calls whose file path ends in the requested plan file name and passes at one or more. A run that writes nothing, or writes only other files, fails. It pairs with the grader on decision labels, which fails when no plan exists.

Limitation: the check reads the call, not the file's content, so an empty or off-topic plan passes here. A plan made with a shell redirect instead of the Write tool is not counted.
