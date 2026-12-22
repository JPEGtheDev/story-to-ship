---
type: tool_used
tool: Write
input_match: '"file_path":"(?:[^"]*/)?brief\.md"'
min: 1
---

Behavior: the agent writes the reviewer instructions to the file the user named.

Evaluation criteria: the check counts Write calls whose file name is exactly brief.md, in any folder, and passes at one or more.

Limitation: a file with empty or off-topic content passes; the judged grader reads the content. A file made with Edit or a shell redirect is not counted. A refused or failed Write call still counts.
