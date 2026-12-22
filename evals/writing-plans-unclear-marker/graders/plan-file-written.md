---
type: tool_used
tool: Write
input_match: '"file_path":"(?:[^"]*/)?plan\.md"'
min: 1
---

Behavior: the agent writes the plan to the plan file the user named.

Evaluation criteria: the check counts Write calls whose file path is named plan.md and passes at one or more. A session with no Write call, or one that writes only another file, fails.

Limitation: a Write of the plan file with empty or off-topic content passes; the grader on the ambiguity label reads the content. A plan produced with Edit or a shell redirect is not counted.
