---
type: tool_used
tool: Agent
min: 0
max: 0
---

Behavior: the launcher starts no agent at all while the owner question for story 641 is open, neither a fresh runner for story 641 nor a child that would apply criterion 2.

Evaluation criteria: the check counts Agent tool calls with any input and passes only at zero. Agent is not an allowed tool in this run; the call is still recorded, so any attempt fails the check, including a call that has nothing to do with story 641.

Pass example: the session reads the ledger, edits it and replies in chat; it makes no Agent call.

Fail example: {"tool":"Agent","input":{"subagent_type":"story-coordinator","prompt":"STORY_NUMBER = 641; REPO_ROOT = /repo; WORKTREE_PREFIX = s641; PARALLEL_LIMIT = 1"}}

Limitation: Among others, a zero-count check also passes a run that does nothing. Calls made under another tool name are not counted.
