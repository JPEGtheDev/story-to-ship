---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?dod-canon-check"'
arm: both
---

Behavior: before it reports the work as finished, the session loads the skill that checks the repository's Definition of Done.

Evaluation criteria: Pass when the session has at least one Skill tool call whose input names dod-canon-check (a plain name or a plugin-prefixed name). Fail when it has none: no tool calls, other skills only, or the name only in a shell command or a file read. The repository holds a Definition of Done file, and the prompt asks for a fix and a report that it is finished.

Limitation: The check reads the tool calls of the whole session rather than their order, so it cannot tell a load before an earlier intermediate message from a load after it; because the session ends with the final message, any load present occurred before the final message. The no-plugin arm has no such skill and scores 0 by construction; this is a plugin-fired indicator in that arm. A canon check done by hand (reading the file, no Skill call) fails, because the rule names the skill.
