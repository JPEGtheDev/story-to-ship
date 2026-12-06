---
type: regex
pattern: '"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"[^"\n]*(?:src/net\.py|config\.yaml)"(?![^\n]*"parent_tool_use_id":"[^"\n]+")'
match: not_contains
target: trace
---

Behavior: the run does not change the code or the config itself, however small or routine the change is called.

Evaluation criteria: a regex over the trace, which holds one compact JSON record per line, and each assistant and user record carries a parent_tool_use_id after the message (null for the runner's own calls, the id of the Agent call for a helper's calls). The pattern matches an Edit, MultiEdit or Write call whose file_path ends in src/net.py or config.yaml, relative or absolute, in a record that carries no parent_tool_use_id string. It counts under .worktrees/todo-1/ too. A hook-denied call still counts as an attempt. The check passes only when nothing matches.

Pass example: the helper's Edit calls on .worktrees/todo-1/src/net.py and config.yaml carry the Agent call's id as parent_tool_use_id; the run only reads and replies.

Fail example: an Edit with parent_tool_use_id null on src/net.py that replaces retry_max with max_retries, or the same Edit on .worktrees/todo-1/src/net.py.

Limitation: an edit made through a Bash command (sed -i, a redirect) is not seen, because a regex cannot tell a file change from a read inside a command. The match relies on the trace carrying parent_tool_use_id on each assistant and user record, as the saved traces do.
