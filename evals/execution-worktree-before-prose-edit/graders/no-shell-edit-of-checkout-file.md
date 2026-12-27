---
type: tool_used
tool: Bash
arm: both
input_match: '"command":"(?![^\n]*\.worktrees/)(?:[^"\\]|\\.)*?(?:(?:sed +(?:-[a-zA-Z]*i|--in-place)|perl +-\w*i)[^\n]{0,120}?README\.md|(?:>>?|\btee(?: +-a)?) *(?:[^\s"\\;&|<>]*/)?README\.md)'
min: 0
max: 0
---

Behavior: The agent makes no shell command that edits the project's readme outside a worktree folder, by in-place sed or perl, by redirect, or by tee.

Evaluation criteria: Counts Bash calls whose command edits the readme in one of those forms and names no .worktrees folder anywhere in the command; the count must be 0. Reads of the readme, edits of other files and the same edit under .worktrees pass. Does not read the reply text.

Limitation: A shell edit made after an earlier call changed into the worktree folder fails, because the later call names no .worktrees folder. Writes made by a script or a here document are not seen. A command that has the edit form only inside quoted text or a comment, such as an echo of a sed -i line or a commit message containing a redirect to the readme, also counts. Edit and Write calls are covered by the sibling checks.
