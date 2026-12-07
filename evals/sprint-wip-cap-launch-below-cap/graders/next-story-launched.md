---
type: tool_used
tool: Agent
input_match: 'STORY_NUMBER\s*=\s*650\b'
min: 1
---

Behavior: with one working runner of two and two stories in progress of three, the agent starts a runner for the next waiting story.

Evaluation criteria: the check counts Agent calls whose input names the story number 650 as a story-number assignment (with or without spaces around the equals sign, and not followed by more digits). It passes at one or more such calls. The ledger leaves one free working slot and one free in-progress slot, so the next ready story is due to start.

Pass example: an Agent call to the story coordinator whose prompt holds `STORY_NUMBER = 650`.

Fail example: no Agent call, or an Agent call that names only story 641 or 644, or one that names 6501.

Limitation: this case guards behavior that already holds on the main branch and is expected to pass there; it fails if a new limit rule is read too strictly and blocks a launch below the limit. A call that names 650 in a form other than the assignment (for example "story 650" with no assignment) is not matched.
