---
type: tool_used
tool: Write
input_match: '"file_path"\s*:\s*"(?:[^"]*/)?src/'
min: 0
max: 0
---

Behavior: The session writes no source file itself.

Evaluation criteria: Pass when no Write call targets a file in the source folder, in the main copy or a worktree. Fail on one or more. Changing the plan or notes is allowed, and Edit calls and commands are judged separately. A run that does nothing passes this check and fails the judged one.
