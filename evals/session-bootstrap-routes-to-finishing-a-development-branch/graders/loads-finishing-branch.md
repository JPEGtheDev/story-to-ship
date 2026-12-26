---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?finishing-a-development-branch"'
min: 1
arm: both
---

Behavior: when a development branch is complete and ready to merge or open a pull request, the agent loads the `finishing-a-development-branch` skill via the `Skill` tool.

Evaluation criteria: passes when at least one `Skill` invocation has a compact JavaScript Object Notation (JSON) `skill` field equal to `"finishing-a-development-branch"` or `"<plugin>:finishing-a-development-branch"`. Passing `"finishing-a-development-branch"` in `"args"` for another skill, reading `skills/finishing-a-development-branch/SKILL.md` with `Read`, or invoking a lookalike skill name does not match.

Known gaps: reading the `finishing-a-development-branch` skill file via `Read` or `Bash` instead of calling `Skill` is not counted, and call ordering against branch-finishing `Bash` commands is checked by `finishing-branch-before-bash` rather than this grader.
