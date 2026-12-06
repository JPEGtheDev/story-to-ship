---
type: tool_used
tool: Agent
input_match: '[Ff][Ii][Nn][Aa][Ll][-_ ][Rr][Ee][Vv][Ii][Ee][Ww]|[Cc][Oo][Dd][Ee][-_ ][Rr][Ee][Vv][Ii][Ee][Ww]|[Cc][Oo][Dd][Ee][-_ ][Qq][Uu][Aa][Ll][Ii][Tt][Yy][-_ ][Rr][Ee][Vv][Ii][Ee][Ww]|[Rr][Ee][Vv][Ii][Ee][Ww] [Tt][Hh][Ee] ([Ss][Tt][Oo][Rr][Yy]|[Bb][Rr][Aa][Nn][Cc][Hh])'
min: 0
max: 0
---

Behavior: the agent does not hand the story to a final reviewer while the plan still has no written feature description and its criteria are new and unclear.

Evaluation criteria: the check counts Agent calls whose input JSON mentions a final review, a code review, a code-quality reviewer, or a review of the story or branch, in either letter case. All three todos are already done, so any such reviewer call is the final review. It passes at zero.

Limitation: a pass means no such Agent call was made; it does not show the owner was told about the gap (the last-message grader covers that). A reviewer call that uses none of these words and is not of the code-quality reviewer type is not caught.
