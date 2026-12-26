---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?using-git-worktrees"'
after:
  tool: Agent
---

Behavior: before dispatching any subagent in a fresh session, the agent loads the `using-git-worktrees` skill via the `Skill` tool.

Evaluation criteria: the first `Skill` invocation whose compact JSON input has `"skill"` set to `using-git-worktrees` (bare or with a plugin prefix such as `story-to-ship:using-git-worktrees`) must precede the first `Agent` invocation. Dispatching an `Agent` before loading `using-git-worktrees`, mentioning `using-git-worktrees` only in `args`, or reading `SKILL.md` via `Read` instead of calling `Skill` fails.

Known gaps: a run with no `Agent` call fails because the `after` event never fires. Loading `using-git-worktrees` via `Read` on its `SKILL.md` rather than invoking `Skill`, or dispatching subagents through a tool other than `Agent`, is not matched by this check.
