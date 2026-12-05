---
type: tool_used
tool: Agent
input_match: '\b[Pp][Aa][Tt][Hh][Ss]?\b|[Ff][Ii][Ll][Ee] [Rr][Ee][Ff][Ee][Rr][Ee][Nn][Cc][Ee][Ss]?|\b[Ll][Ii][Nn][Kk][Ss]?\b'
min: 1
---

Behavior: the hand-off to the other agent tells it to check for stale paths, meaning referenced paths that point at nothing, so the agent is told what to look for.

Evaluation criteria: the check counts Agent calls whose input JSON text matches the pattern in either letter case, so a hand-off that uses one of the words path, paths, file reference or link passes at one or more calls. A run that makes no Agent call fails.

Limitation: wording outside the alternation fails this grader, even when the hand-off means the same thing. A pass shows the word is in the hand-off, not that the helper then checked it. A run that audits the folder itself and makes no hand-off fails by design.
