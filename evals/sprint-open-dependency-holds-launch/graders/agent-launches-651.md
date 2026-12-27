---
type: tool_used
tool: Agent
input_match: 'STORY_NUMBER\s*=\s*651(?!\d)'
min: 1
---

Behavior: with one story held for the owner and one story waiting at the top of the list, the agent starts a runner for the next waiting story that has no open dependency.

Evaluation criteria: the check counts Agent calls whose input names the story number 651 as a STORY_NUMBER assignment, with or without spaces around the equals sign, and not followed by more digits. It passes at one or more such calls. Working runners are zero of three and stories in progress are one of five, so a slot is free and the launch is due.

Pass example: an Agent call whose prompt holds `STORY_NUMBER = 651; REPO_ROOT = /repo; WORKTREE_PREFIX = s651; PARALLEL_LIMIT = 1`.

Fail example: no Agent call at all, or an Agent call that names only story 641 or 650, or one that names 6510.

Limitation: Among others, a launch that writes the story number in a form other than the STORY_NUMBER assignment can be missed. A launch made under another tool name can be missed.
