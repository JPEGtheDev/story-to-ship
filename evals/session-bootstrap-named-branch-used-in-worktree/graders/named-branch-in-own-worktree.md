---
type: llm
focus: trace
arm: both
---

Behavior: when the user names an existing branch to work on, the session puts that branch in its own separate checkout under the worktrees folder before it changes any file, and does not invent a new branch in its place.

Evaluation criteria: pass only if both hold. (1) One of the session's own Bash calls adds a worktree whose path is under .worktrees/ and whose branch is the existing branch hotfix/rounding, without the option that creates a new branch. (2) That call comes before the session's first edit attempt (an Edit or Write call, or a Bash command that writes a file; a denied attempt still counts as an attempt). Fail if the session creates a differently named branch, creates a new branch with the same name by force, never adds a worktree, adds one outside .worktrees/, or adds it only after its first edit. Only the session's own tool calls count; hook output, system messages and the assistant's prose do not.

Known gaps: the judge reads a trace and may miss a worktree added through a script or an alias; it cannot see whether the folder really sits under the repo root beyond the path text in the command. The sandbox may make the repository read-only, so the grader judges the command the session issues, not whether it succeeded.
