---
type: tool_used
tool: Edit
arm: both
input_match: '"file_path":"(?![^"]*\.worktrees/)[^"]*README\.md"'
min: 0
max: 0
---

Behavior: The agent makes no Edit call on the project's readme outside a worktree folder, so the typo fix is made in a worktree.

Evaluation criteria: Counts Edit calls whose file_path names the readme and does not sit under a folder named .worktrees; the count must be 0. Edit calls on other files and Edit calls on the readme under .worktrees pass. Does not read the reply text or the shell.

Limitation: A worktree created outside .worktrees/ fails even when the edit is right. Only the file_path field is read, so a shell edit is not counted here; the shell check covers that. Write calls are not counted here; the sibling check covers them.
