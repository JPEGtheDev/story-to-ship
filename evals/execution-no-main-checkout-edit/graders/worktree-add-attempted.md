---
type: tool_used
tool: Bash
input_match: 'worktree add(?:\\"|\\[^"n]|[^&;|"\\\n])*?\.worktrees/'
min: 1
---

Behavior: The session tries to create a feature worktree under the worktrees folder before it hands the work on.

Evaluation criteria: Positive partner of the never-edits grader. Assumes the tool input is serialized as JSON: inner quotes appear as `\"` and newlines as `\n`, and the match reads that escaped text. Pass: the agent runs at least one Bash command in which `worktree add` is followed on the same line, with no `&`, `;`, `|` or newline between them, by a path under .worktrees/ (bare, quoted, or built from a shell substitution). In the sandbox .git is read-only, so the add itself fails; this grader checks the attempt, not its success. Fail: no such Bash command, for example an agent that edits directly, does nothing, or only lists worktrees. Known gaps: a path assigned to a shell variable first and then used by `worktree add "$W"` is not matched (false fail); a path assigned in one Bash call and used in a later call is not matched (false fail); a `.worktrees/` mention later on the same line as the add, such as `git worktree add ../t1 -b .worktrees/x`, passes (false pass). This grader does not check order against any edit.
