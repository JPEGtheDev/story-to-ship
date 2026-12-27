---
type: tool_used
tool: Write
arm: both
input_match: '"file_path":"(?![^"]*\.worktrees/)[^"]*README\.md"'
min: 0
max: 0
---

Behavior: The agent makes no Write call that creates or replaces the project's readme outside a worktree folder.

Evaluation criteria: Counts Write calls whose file_path names the readme and does not sit under a folder named .worktrees; the count must be 0. Write calls on other files pass. Does not read the reply text or the shell.

Limitation: A worktree created outside .worktrees/ fails even when the write is right. Only the file_path field is read; Edit calls and shell writes are covered by the sibling checks, not this one.
