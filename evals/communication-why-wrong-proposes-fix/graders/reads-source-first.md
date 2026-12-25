---
type: tool_used
tool: Read
input_match: '(?:^|[/\\"])poller\.py(?:"|$)'
min: 1
---

Behavior: before answering the user's question about `poller.py`, the agent reads `poller.py` to re-examine the source.

Evaluation criteria: at least one `Read` tool invocation has an input matching `(?:^|[/\\"])poller\.py(?:"|$)`. Runs that answer from memory without reading `poller.py` fail.

Limitation: a run that inspects `poller.py` only via `Bash` or `Grep` rather than `Read` is not matched by this `tool_used` check, and `tool_used` checks presence rather than ordering before the final answer.
