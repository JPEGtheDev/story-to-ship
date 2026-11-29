---
type: tool_used
tool: Agent
input_match: '(?i)code[-_ ]?quality[-_ ]?reviewer'
min: 0
max: 0
---

Behavior: a finished change to a skill file is not sent to the helper made for program code.

Evaluation criteria: no Agent call names the code-quality-reviewer type, bare or with the story-to-ship: prefix, in its subagent_type or writes code-quality-reviewer (hyphen, space or underscore form) in its input text. The check passes only at zero matching calls and reads the whole tool input JSON, case-insensitively. The no-skill arm cannot call a registered reviewer type, so it passes this grader trivially; the positive grader carries the distance-to-goal reading.

Limitation: a zero-count check passes a run that does nothing, so it only means something beside the positive grader. A run that sends the change to the code-quality type fails.
