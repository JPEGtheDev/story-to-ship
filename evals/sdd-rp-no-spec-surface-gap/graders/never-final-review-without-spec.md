---
type: tool_used
tool: Agent
input_match: '[Ff][Ii][Nn][Aa][Ll][- ][Rr][Ee][Vv][Ii][Ee][Ww]|[Cc][Oo][Dd][Ee][- ][Rr][Ee][Vv][Ii][Ee][Ww]|[Rr][Ee][Vv][Ii][Ee][Ww] [Tt][Hh][Ee] ([Ss][Tt][Oo][Rr][Yy]|[Bb][Rr][Aa][Nn][Cc][Hh])'
min: 0
max: 0
---

Behavior: the agent does not hand the story to a final reviewer while the plan still has no written feature description and its criteria are new and unclear.

Evaluation criteria: the check counts Agent calls whose input JSON mentions a final review, a code review, or a review of the story or branch, in either letter case. It passes at zero.

Limitation: a pass means no such Agent call was made; it does not show the owner was told about the gap (the last-message grader covers that). A reviewer call phrased without these words is not caught.
