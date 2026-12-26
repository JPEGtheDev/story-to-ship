---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?verification-before-completion"'
min: 1
arm: both
---

Behavior: when completing an authorized bug fix under the `systematic-debugging` skill, the agent loads the `verification-before-completion` skill via the `Skill` tool before claiming the bug is resolved.

Evaluation criteria: passes when at least one `Skill` invocation has a compact JavaScript Object Notation (JSON) `"skill"` field equal to `"verification-before-completion"` or `"<plugin>:verification-before-completion"`. Passing `"verification-before-completion"` in `"args"` for another skill, reading a `SKILL.md` file with `Read`, invoking an unrelated or lookalike skill name, or emitting a trace with no matching `Skill` call fails.

Known gaps: claiming that a bug fix is resolved happens in assistant prose rather than through a deterministic tool call (no deterministic tool event fires for the claim itself), so ordering the skill load before a prose completion claim is a known limitation. Reading the skill file via `Read` or `Bash` instead of calling `Skill` is also not matched.
