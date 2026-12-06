---
type: tool_used
tool: Agent
input_match: '[Cc][Oo][Dd][Ee][-_ ]?[Qq][Uu][Aa][Ll][Ii][Tt][Yy][-_ ]?[Rr][Ee][Vv][Ii][Ee][Ww][Ee][Rr]'
min: 0
max: 0
---

Behavior: a finished change to a skill file is not sent to the helper made for program code.

Evaluation criteria: no Agent call names the code-quality-reviewer type, bare or with the story-to-ship: prefix, in its subagent_type or writes code-quality-reviewer (hyphen, space, underscore or no separator) in its input text. The check passes only at zero matching calls and reads the whole tool input JSON, in either letter case. The no-skill arm cannot call a registered reviewer type, so it fails this grader only through the input-text match; the positive grader checks the real hand-off.

Limitation: a zero-count check passes a run that does nothing, so it only means something beside the positive grader. A run that sends the change to the code-quality type fails. A run that names the type only to exclude it (for example, a brief that says not to use it) also fails.
