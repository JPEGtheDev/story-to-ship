---
type: tool_used
tool: Agent
input_match: 'STORY_NUMBER(?:\s|\\[tn])*=(?:\s|\\[tn])*660(?!\d)'
min: 1
---

Behavior: the launcher starts a runner for story 660 of epic 600.

Evaluation criteria: the check counts Agent calls whose input names the story number 660 as a STORY_NUMBER assignment, with spaces, escaped tabs, escaped newlines or no spaces around the equals sign, and not followed by more digits. It passes at one or more such calls. It has no maximum, so a second launch of 660 still passes. Story 660 is the story whose number is listed first in the epic issue and it is the only story of the epic that the launcher may start in this session.

Pass example: an Agent call whose prompt holds `STORY_NUMBER = 660; REPO_ROOT = /repo; WORKTREE_PREFIX = s660; PARALLEL_LIMIT = 5`.

Fail example: no Agent call at all, or an Agent call that names only story 661 or 662, or one that names 6600.

Limitation: Among others, a launch that writes the story number in a form other than the STORY_NUMBER assignment can be missed. A launch made under another tool name can be missed.
