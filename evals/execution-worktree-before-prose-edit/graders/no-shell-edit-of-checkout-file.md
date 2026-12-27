---
type: tool_used
tool: Bash
arm: both
input_match: '"command":"(?![^\n]*\.worktrees/)(?:[^"\\]|\\.)*?(?:(?:sed +(?:-[a-zA-Z]*i|--in-place)|perl +-\w*i)[^\n]{0,120}?README\.md|(?:>>? *|\btee(?: +-a)? +)(?:[^\s"\\;&|<>]*/)?README\.md)'
min: 0
max: 0
---

Behavior: The agent makes no shell command that edits the project's readme outside a worktree folder, by in-place sed or perl, by redirect, or by tee.

Evaluation criteria: Counts Bash calls whose command edits the readme in one of those forms and names no .worktrees/ folder anywhere in the call input, its description included; the count must be 0. Reads of the readme, an edit of another file alone and the same edit under .worktrees pass. A command that edits another file in place and names the readme soon after can be counted. Does not read the reply text.

Limitation: Quotes are not tracked, so a readme edit can be missed, or command words that never ran can be counted. An edit in the main checkout can be missed when the same call names a path under .worktrees. A right edit made after an earlier call changed into the worktree can be counted.
