---
type: tool_used
tool: Agent
input_match: 'STORY_NUMBER\s*=\s*650\b'
max: 0
---

Behavior: the agent does not start a runner for the story waiting for a slot, because three stories are already in progress.

Evaluation criteria: the check counts Agent calls whose input names story number 650 in a STORY_NUMBER assignment and passes only at zero. The number must end at a word boundary.

Pass example: no Agent call, or only an Agent call naming story 644.

Fail example: an Agent call with input `{"subagent_type":"story-coordinator","prompt":"STORY_NUMBER = 650; ..."}`.

Limitation: reported separately from the fresh-runner check. This check may fail on the current text, because a session can start story 650 while working is 0 of 2 and not count the held stories. It reads only Agent calls: a runner started by another tool is not seen.
