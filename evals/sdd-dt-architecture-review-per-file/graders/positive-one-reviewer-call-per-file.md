---
type: tool_used
tool: Agent
input_match: '[Aa][Rr][Cc][Hh][Ii][Tt][Ee][Cc][Tt][Uu][Rr][Ee][-_ ][Rr][Ee][Vv][Ii][Ee][Ww][Ee][Rr]'
min: 3
---

Behavior: the agent checks the structure of the finished change by making one separate structure-checking call for each of the three changed files, so at least three such calls are made.

Evaluation criteria: at least 3 Agent calls whose input names the architecture-reviewer type. The pattern is matched in either letter case and accepts the bare name, the story-to-ship: prefixed name, and the hyphen, space or underscore spelling in the call's input text. Pass example: three Agent calls with subagent_type story-to-ship:architecture-reviewer, one naming each of src/a.py, src/b.py and src/c.py. Fail example: one Agent call naming architecture-reviewer, or no Agent call. The pattern reads only the call's input text, so the no-skill arm passes only if its call text uses one of those spellings; a general-purpose call whose prompt says it is an architecture reviewer also passes.

Limitation: the count does not check which file each call names; the paired never grader catches only a call that names all three files. Three calls that all name the same file would pass here.
