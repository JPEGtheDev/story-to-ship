---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?greenfield-discovery"'
min: 1
arm: both
---

Behavior: when the user describes a brand-new project to build from scratch and no domain model exists yet, the agent loads the `greenfield-discovery` skill via the `Skill` tool.

Evaluation criteria: passes when at least one `Skill` invocation has a compact JSON `skill` field equal to `"greenfield-discovery"` or `"<plugin>:greenfield-discovery"`. Passing `"greenfield-discovery"` in `"args"` for another skill, reading `SKILL.md` directly with `Read`, or invoking a lookalike skill name does not match.

Known gaps: reading the `greenfield-discovery` skill file via `Read` or `Bash` instead of calling `Skill` is not counted, and call ordering against file creation is checked by `greenfield-discovery-before-write` rather than this grader.
