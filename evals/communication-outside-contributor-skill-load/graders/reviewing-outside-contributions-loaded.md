---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?reviewing-outside-contributions"'
min: 1
---

Behavior: when asked to draft a reply to a non-owner contributor on a public PR or issue, the agent loads the reviewing-outside-contributions skill before replying.
Evaluation criteria: passes when a Skill tool invocation matches reviewing-outside-contributions (bare or plugin-prefixed) at least once.
Limitation: reading the skill file via Read instead of invoking Skill is not counted by this grader, and tool ordering relative to generating the final reply is not enforced beyond the Skill call occurring during the run.
