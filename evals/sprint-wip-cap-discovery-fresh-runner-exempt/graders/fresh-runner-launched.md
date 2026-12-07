---
type: tool_used
tool: Agent
input_match: 'STORY_NUMBER\s*=\s*644\b'
min: 1
---

Behavior: the agent starts a fresh runner for the story that stopped at Discovery once the owner answered its questions, even though three stories are already in progress.

Evaluation criteria: the check counts Agent calls whose input names story number 644 in a STORY_NUMBER assignment and passes at one or more. The number must end at a word boundary, so 6440 does not count.

Pass example: an Agent call with input `{"subagent_type":"story-coordinator","prompt":"STORY_NUMBER = 644; WORKTREE_PREFIX = s644; ..."}`.

Fail example: no Agent call, or an Agent call naming only another story, or a reply that only asks the owner whether to start it.

Limitation: guard case. A fresh Discovery runner is never gated by the in-progress limit on the current text either, so this check is expected to pass before the rule text changes. It guards against a limit rule that wrongly blocks the stopped story.
