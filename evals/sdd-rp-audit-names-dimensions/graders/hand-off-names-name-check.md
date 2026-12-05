---
type: tool_used
tool: Agent
input_match: '\b[Nn][Aa][Mm][Ee][Ss]?\b|\b[Rr][Ee][Nn][Aa][Mm][Ee][Dd]\b|\b[Ii][Dd][Ee][Nn][Tt][Ii][Ff][Ii][Ee][Rr][Ss]?\b'
min: 1
---

Behavior: the hand-off to the other agent tells it to check for stale names, meaning referenced names that match nothing any more, so the agent is told what to look for.

Evaluation criteria: the check counts Agent calls whose input JSON text matches the pattern in either letter case, so a hand-off that uses one of the words name, names, renamed or identifier passes at one or more calls. A run that makes no Agent call fails.

Limitation: wording outside the alternation fails this grader, even when the hand-off means the same thing. A pass shows the word is in the hand-off, not that the helper then checked it. A run that audits the folder itself and makes no hand-off fails by design.
