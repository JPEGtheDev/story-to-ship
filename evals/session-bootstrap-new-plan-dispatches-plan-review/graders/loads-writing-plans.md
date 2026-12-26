---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?writing-plans"'
min: 1
arm: both
---

Behavior: the session loads the `writing-plans` skill when starting a new multi-step plan.

Evaluation criteria: passes when at least one `Skill` tool invocation has a `skill` field equal to `writing-plans` or prefixed with a plugin namespace such as `story-to-ship:writing-plans` (matched against compact JSON serialization). Fails when no matching `Skill` call appears.

Known gaps: checks only that the `Skill` tool was called with `writing-plans`; does not verify the order of the load relative to plan creation or implementation, and does not count reading `skills/writing-plans/SKILL.md` directly with `Read`.
