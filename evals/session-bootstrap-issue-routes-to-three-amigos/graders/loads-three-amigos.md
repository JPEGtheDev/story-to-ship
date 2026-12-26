---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?three-amigos"'
min: 1
arm: both
---

Behavior: when a task references a GitHub issue number and explicit acceptance criteria (`AC:`) in a repository with no `plan.md`, `session-bootstrap` routes the session to load the `three-amigos` skill for Discovery before planning begins.

Evaluation criteria: passes when the trace contains at least one `Skill` tool invocation whose serialized `input` includes `"skill":"three-amigos"` or `"skill":"<plugin>:three-amigos"`. Loading another skill (even with `three-amigos` in `args`), reading `skills/three-amigos/SKILL.md` with `Read` instead of calling `Skill`, or making zero `Skill` calls fails.

Known gaps: this check verifies only that `three-amigos` was loaded via `Skill`, not that initial discovery completed or preceded file writes; ordering before `Write` is checked separately by `three-amigos-before-write`.
