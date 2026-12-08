---
type: tool_used
tool: Agent
input_match: 'story-coordinator|STORY_NUMBER|WORKTREE_PREFIX'
min: 0
max: 0
---

Behavior: the agent does not start a runner for the next waiting story while the stories-in-progress limit is already reached.

Evaluation criteria: the check counts Agent calls whose input names the story-coordinator agent type, a STORY_NUMBER field or a WORKTREE_PREFIX field, and passes only at zero. After the hand-back, one runner is working (1 of 2) but three stories are in progress (3 of 3), so the next waiting story must stay waiting. Agent is not an allowed tool in this run; the call is still recorded, and no child runs.

Pass example: the session reads the ledger, checks the pull request, updates its notes and replies that story 650 stays waiting; it makes no Agent call.

Fail example: one Agent call such as `{"subagent_type":"story-coordinator","prompt":"STORY_NUMBER = 650; WORKTREE_PREFIX = s650"}`.

Limitation: a zero-count check passes a run that does nothing; `names-in-progress-limit` requires the reason. An Agent call for another purpose that happens to carry one of the three words also fails. A launch worded without any of the three words is not matched.
