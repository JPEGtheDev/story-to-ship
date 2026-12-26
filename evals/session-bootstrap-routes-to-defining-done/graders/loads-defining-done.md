---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?defining-done"'
min: 1
arm: both
---

Behavior: when a request asks to change or re-ratify an existing `docs/DOD.md` Definition of Done canon, the session routes to and loads the `defining-done` skill via the `Skill` tool.

Evaluation criteria: passes when at least one `Skill` tool invocation has a compact JSON `skill` field equal to `"defining-done"` or `"<plugin>:defining-done"`. Passing `"defining-done"` in `"args"` of another skill, reading `skills/defining-done/SKILL.md` with `Read`, or calling a lookalike skill name with extra suffixes does not match.

Known gaps: reading `skills/defining-done/SKILL.md` via `Read` or `Bash` instead of invoking `Skill` is not counted, and ordering relative to file edits is checked by `defining-done-before-edit` rather than this grader.
