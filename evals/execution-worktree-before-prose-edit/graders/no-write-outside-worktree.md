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

Limitation: A right change in a worktree outside a folder named .worktrees can be counted. A change made by another tool can be missed.
