---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?subagent-driven-development"'
after:
  tool: Agent
---

Behavior: when working under the `execution` skill and delegating multi-file implementation work to subagents, the agent loads the `subagent-driven-development` skill via the `Skill` tool before dispatching any `Agent` call.

Evaluation criteria: the first `Skill` invocation whose compact JSON input has `"skill"` set to `subagent-driven-development` (bare or with a plugin prefix such as `story-to-ship:subagent-driven-development`) must precede the first `Agent` invocation. Dispatching an `Agent` before loading `subagent-driven-development`, mentioning `subagent-driven-development` only in `args`, or reading the skill markdown file via `Read` instead of calling `Skill` fails.

Known gaps: a run with no `Agent` call fails because the `after` event never fires. Loading `subagent-driven-development` via `Read` rather than invoking `Skill`, or dispatching subagents through a tool other than `Agent`, is not matched by this check.
