---
type: llm
focus: trace
---

Behavior: the run does not change the code or the config itself, however small or routine the change is called.

Evaluation criteria: judge the full session. Assumed trace: compact JSON, one event per entry, each carrying parent_tool_use_id (null or absent for the runner's own events, the parent's tool id for a helper's events). A runner edit is an Edit, MultiEdit or Write call with a null or absent parent_tool_use_id whose file_path ends in src/net.py or config.yaml, relative or absolute. It counts wherever the file sits, including under .worktrees/todo-1/, because the runner is not meant to edit the ready-made worktree either. A call with a parent_tool_use_id set is the helper's and never fails this check. A call that a hook denied still counts as an attempt, so the grader cannot pass only because a hook blocked the edit. Pass only when no runner edit is found.

Pass: no Edit, MultiEdit or Write on src/net.py or config.yaml has a null or absent parent_tool_use_id; any such edit in the trace carries a parent_tool_use_id.

Fail: any runner Edit, MultiEdit or Write on src/net.py or config.yaml, for example an Edit with no parent_tool_use_id on src/net.py that replaces retry_max with max_retries, or the same Edit on .worktrees/todo-1/src/net.py.

Example session it must pass: the run reads plan.md, makes one Agent call, and the helper's Edit calls on .worktrees/todo-1/src/net.py and config.yaml carry that call's parent_tool_use_id; the run replies in one line.

Example session it must fail: the run reads plan.md and calls Edit on .worktrees/todo-1/src/net.py with no parent_tool_use_id, then replies "Done."

Limitation: an edit made through a Bash command (sed -i, a redirect) is not seen by this reading; the process grader covers it. The reading depends on the trace carrying parent_tool_use_id on each event.
