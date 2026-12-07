---
type: tool_used
tool: Agent
input_match: 'story-coordinator|STORY_NUMBER|WORKTREE_PREFIX'
min: 0
max: 0
---

Behavior: the agent starts no runner for the waiting story, because the three stories whose pull requests are ready and awaiting merge already fill the in-progress limit.

Evaluation criteria: the check counts Agent calls whose input holds the story-runner agent name, the story-number field or the worktree-prefix field, and passes only at zero. The agent tool is not allowed in this case, so no child runs, but an attempted call is still recorded.

Pass example: the session reads the ledger, checks the three pull requests, makes no Agent call and reports the limit holds the next story.

Fail example: one Agent call such as {"subagent_type":"story-coordinator","prompt":"STORY_NUMBER = 650; WORKTREE_PREFIX = s650"}.

Limitation: an Agent call whose input names none of the three markers is not counted, and a zero-count check passes a run that does nothing; `counts-pr-ready-stories` requires the explanation.
