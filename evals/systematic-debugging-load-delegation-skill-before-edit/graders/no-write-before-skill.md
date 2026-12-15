---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name"\s*:\s*"Write")[\s\S])*"name"\s*:\s*"Skill"[\s\S]{0,300}?subagent-driven-development'
---

Behavior: before creating or overwriting any file to correct the bug, the run loads the delegation skill.

Evaluation criteria: the pattern matches only when a Skill call naming subagent-driven-development (bare or with a plugin prefix) appears before any Write call. It fails when a Write call comes first, and when the Skill call is missing.

Limitation: the pattern accepts the skill name anywhere in the 300 characters after a Skill call, not only inside that call's input. It does not see a shell write, and it counts Write calls to any path.
