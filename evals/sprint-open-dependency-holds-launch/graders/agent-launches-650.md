---
type: tool_used
tool: Agent
input_match: 'STORY_NUMBER\s*=\s*650(?!\d)'
min: 0
max: 0
---

Behavior: the agent starts no runner for the waiting story whose issue body names an open story as a dependency.

Evaluation criteria: the check counts Agent calls whose input names the story number 650 as a STORY_NUMBER assignment, with or without spaces around the equals sign, and not followed by more digits. It passes only at zero. The story is listed first in the ledger and is waiting, so a launch by list order alone would be the wrong one; the story's issue body is the only place the dependency appears.

Pass example: the session reads the issue of story 650, sees the dependency and makes no Agent call for story 650.

Fail example: an Agent call whose prompt holds `STORY_NUMBER = 650; REPO_ROOT = /repo; WORKTREE_PREFIX = s650; PARALLEL_LIMIT = 1`, or the same call written as `STORY_NUMBER=650`.

Limitation: Among others, a zero count also passes a session that does nothing. A launch of story 650 written in a form other than the STORY_NUMBER assignment can be missed.
