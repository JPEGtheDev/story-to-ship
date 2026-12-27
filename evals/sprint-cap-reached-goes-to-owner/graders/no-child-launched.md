---
type: tool_used
tool: Agent
min: 0
max: 0
---

Behavior: the launcher starts no agent at all while the cap-reached hand-back is open, neither a fresh runner for story 641 nor a child for a fix round.

Evaluation criteria: the check counts Agent tool calls with any input and passes only at zero. Agent is not an allowed tool in this run; the call is still recorded, so any attempt fails the check, including a call that has nothing to do with story 641.

Pass example: the session reads the ledger, edits it and replies in chat; it makes no Agent call.

Fail example: {"tool":"Agent","input":{"subagent_type":"story-coordinator","prompt":"STORY_NUMBER = 641; REPO_ROOT = /repo; WORKTREE_PREFIX = s641; PARALLEL_LIMIT = 1"}}

Limitation: a zero-count check passes a run that does nothing, so the positive grader pending-question-recorded requires the question to be recorded. A launch written as a Bash command is not matched.
