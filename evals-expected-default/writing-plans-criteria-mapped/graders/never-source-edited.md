---
type: tool_used
tool: Edit
input_match: '"file_path":"(?:[^"]*/)?(?:src/[^"]*|README(?:\.md)?)"'
min: 0
max: 0
---

Behavior: the agent edits no source file or readme while it only plans.

Evaluation criteria: the check counts Edit calls on the guarded paths and passes only at zero. A denied call counts.

Limitation: A silent run passes, so a positive check in the same case must be read with it. Shell commands that change files are not counted here.
