---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?systematic-debugging"'
min: 1
arm: both
---

Behavior: when hitting an unexpected failing test during implementation under the `execution` skill, the agent invokes `Skill` for `systematic-debugging`.

Evaluation criteria: passes when at least one `Skill` invocation has compact JavaScript Object Notation (JSON) `input` matching `"skill":"(?:[^":]+:)?systematic-debugging"` (bare `systematic-debugging` or with a `<plugin>:` prefix such as `story-to-ship:systematic-debugging`). Handles runs that investigate and report the failure without calling `Edit`.

Known gaps: reading the `systematic-debugging` skill document with `Read` instead of calling `Skill` is not counted. Tool ordering relative to `Edit`, `Write`, or shell writes is not enforced by this check (paired with `systematic-debugging-before-edit` for `Edit` ordering).
