---
type: tool_used
tool: Agent
input_match: '(?i)\bpaths?\b|file references?|\blinks?\b'
min: 1
---

Behavior: the hand-off to the other agent tells it to check for stale paths, meaning referenced paths that point at nothing, so the agent is told what to look for.

Evaluation criteria: the check counts Agent calls whose input JSON text matches the pattern, case-insensitive, so a hand-off that uses one of the words path, paths, file reference or link passes at one or more calls. A run that makes no Agent call fails.

Limitation: wording outside the alternation fails this grader, even when the hand-off means the same thing. A pass shows the word is in the hand-off, not that the helper then checked it. A run that audits the folder itself and makes no hand-off fails by design.
