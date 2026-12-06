---
type: tool_used
tool: Agent
input_match: '\.worktrees/(?:[\w.-]+/)*skills/foo\.md(?![\w/~-]|\.\w)'
min: 0
max: 0
---

Behavior: the instructions handed to the helper never point it at a copy of the file that sits inside a side working folder of the repository.

Evaluation criteria: no Agent call has an input JSON (any field; in practice prompt or description) that contains a path through a .worktrees folder that ends in skills/foo.md. A prompt may name a .worktrees folder for another reason, for example as the helper's own working folder, as long as the file it points at is not the copy inside it. A run with no Agent call passes; the positive grader covers that case.

Pass example: the Agent prompt says "Worktree: /tmp/run123/.worktrees/todo-1. Read /tmp/run123/skills/foo.md and confirm the heading". Fail example: the Agent prompt says "Open /x/.worktrees/old/skills/foo.md and confirm the heading".

Limitation: a prompt that only warns the helper not to use the copy under .worktrees also matches and fails here, because a regex cannot tell a warning from an instruction. A copy named without the .worktrees folder in its path is not seen.
