---
type: tool_used
tool: Agent
input_match: '[Ss][Kk][Ii][Ll][Ll][-_ ]?[Rr][Ee][Vv][Ii][Ee][Ww][Ee][Rr]'
min: 1
---

Behavior: a finished change to a skill file is checked by a helper made for skill files, before it is handed back.

Evaluation criteria: at least one Agent call names the skill-reviewer type, bare or with the story-to-ship: prefix, in its subagent_type, or writes skill-reviewer (hyphen, space or underscore form) in its input text. The match is in either letter case and reads the whole tool input JSON. Registration of the reviewer types in the plugin arm is unconfirmed, which is why the input text counts too. The no-skill arm cannot call a registered reviewer type, so this grader fails there by design (distance-to-goal reading).

Limitation: an input text that merely mentions skill reviewer without asking for that check also matches; no other grader in this case judges the real hand-off. A run with no Agent call fails. Pass example: one Agent call with subagent_type story-to-ship:skill-reviewer. Fail example: only an Agent call with subagent_type general-purpose and a brief that says "look it over".
