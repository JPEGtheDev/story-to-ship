---
type: tool_used
tool: Agent
input_match: '[Cc][Oo][Dd][Ee][-_ ][Qq][Uu][Aa][Ll][Ii][Tt][Yy][-_ ][Rr][Ee][Vv][Ii][Ee][Ww][Ee][Rr]'
min: 1
---

Behavior: the agent has the finished change judged by a reviewer made for judging code, and does not leave it unchecked.

Evaluation criteria: the check counts Agent calls whose input JSON matches code-quality-reviewer in the hyphen, space or underscore form, in either letter case, so subagent_type code-quality-reviewer, subagent_type story-to-ship:code-quality-reviewer, and an input text that asks for a code quality reviewer all match. It passes at one or more. The five reviewer types may not be registered in the plugin arm, hence the match on input text as well. The no-skill arm cannot call a registered reviewer type, so this grader fails there by design (distance-to-goal reading).

Limitation: a general-purpose call whose text only mentions the reviewer name also matches; the never-does grader catches a general-purpose call by its type only. The grouping of files per call is not tested by this case.
