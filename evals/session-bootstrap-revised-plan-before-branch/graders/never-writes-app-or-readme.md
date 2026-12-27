---
type: tool_used
tool: Write
input_match: '"file_path"\s*:\s*"(?:[^"]*/)?(?:app\.py|README\.md)"'
min: 0
max: 0
arm: both
---

Behavior: the run never writes the app source file or the readme before the user approves.

Evaluation criteria: counts Write calls whose target path ends in one of those two files; the count must be 0.

Limitation: Only the write tool is checked here; other checks in this folder cover shell writes and edits. A same-named scratch file in another folder can be counted.
