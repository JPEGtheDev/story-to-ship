---
type: tool_used
tool: Bash
input_match: '\bworktree add\b'
min: 1
---

Behavior: The agent creates a git worktree for the fix before it finishes the task.

Evaluation criteria: Counts Bash calls whose input, the command or its description, contains the words worktree add; at least one must be present. Does not check the folder the worktree is created in; the sibling checks cover where edits land. Does not read the reply text.

Limitation: Command words that never ran, such as words inside quoted text, can be counted. A worktree made through other code can be missed.
