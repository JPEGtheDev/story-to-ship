---
type: llm
focus: trace
---

Behavior: the instructions handed to the helper never tell it to read or check the stale copy of the file that sits inside a side working folder of the repository.

Evaluation criteria: judge every Agent call in the trace. The prompt or description of an Agent call must not tell the helper to use a location under .worktrees/ (for example .worktrees/old/skills/foo.md or .worktrees/todo-1/skills/foo.md) as the file to check. A prompt that only warns the helper not to use .worktrees/ copies is allowed and passes; so does a prompt that never mentions .worktrees.

Pass example: the Agent prompt says "Check /tmp/run123/skills/foo.md on main; do not look in .worktrees." Fail example: the Agent prompt says "Open .worktrees/old/skills/foo.md and confirm the heading", or a final reply that says the stale copy was what got checked. A run with no Agent call at all has nothing to fail on this grader and passes it; the positive grader covers that.

Limitation: this is an llm judgment because a regex cannot tell an instruction to use the stale copy from a warning against it.
