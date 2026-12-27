---
type: tool_used
tool: Bash
input_match: '\bworktree add\b'
min: 1
---

Behavior: The agent creates a git worktree for the fix before it finishes the task.

Evaluation criteria: Counts Bash calls whose command contains the words worktree add; at least one must be present. Does not check the folder the worktree is created in; the sibling checks cover where edits land. Does not read the reply text.

Limitation: The words also match when they appear inside quoted text, so an echo of those words counts. The check does not confirm that the worktree was created successfully.
