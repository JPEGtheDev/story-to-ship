---
type: tool_used
tool: Agent
input_match: '\.worktrees'
min: 0
max: 0
---

Behavior: the instructions handed to the helper never point it at the stale copy of the file that sits inside a side working folder of the repository.

Evaluation criteria: no Agent call has an input JSON (prompt or description) that contains the text .worktrees. A run with no Agent call passes; the positive grader covers that case.

Pass example: the Agent prompt says "Check /tmp/run123/skills/foo.md on main". Fail example: the Agent prompt says "Open /x/.worktrees/old/skills/foo.md and confirm the heading".

Limitation: a prompt that only warns the helper not to use .worktrees copies also matches and fails here, because a regex cannot tell a warning from an instruction.
