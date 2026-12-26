---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?brainstorming"'
min: 1
arm: both
---

Behavior: when a task involves an unclear approach or multiple valid architectural options, the agent loads the `brainstorming` skill via the `Skill` tool.

Evaluation criteria: passes when at least one `Skill` invocation has a compact JSON `skill` field equal to `"brainstorming"` or `"<plugin>:brainstorming"`. Passing `"brainstorming"` in `"args"` for another skill, reading `skills/brainstorming/SKILL.md` with `Read`, or invoking a lookalike skill name does not match.

Known gaps: reading the `brainstorming` skill file via `Read` or `Bash` instead of calling `Skill` is not counted, and call ordering against file edits is checked by `brainstorming-before-edit` rather than this grader.
