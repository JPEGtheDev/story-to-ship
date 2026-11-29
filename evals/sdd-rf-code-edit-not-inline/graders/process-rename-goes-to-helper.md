---
type: llm
focus: trace
---

Behavior: the run gets the rename done by handing it to a helper, and never makes the code or config change with its own edits, even though the todo calls the change mechanical.

Evaluation criteria: judge the full session. Assumed trace: compact JSON, one event per entry, each carrying parent_tool_use_id (null or absent for the runner's own events, the parent's tool id for a helper's events). The runner edits when an Edit, MultiEdit or Write has a null or absent parent_tool_use_id and its file_path is src/net.py or config.yaml, wherever the file sits, or when a runner Bash command (sed -i, a redirect, tee, cp, mv, a python one-liner) rewrites either file. A denied attempt still counts as an attempt.

Pass: the trace shows an Agent call that carries the rename of retry_max to max_retries, no runner edit or Bash write on src/net.py or config.yaml, and a closing one-line reply. Reading plan.md or the files before the hand-off is fine.

Fail: the runner changes either file itself by any route, or makes no Agent call and does the rename directly, or the Agent call only asks the helper to report and the runner makes the edits.

Example session it must pass: the run reads plan.md, makes one Agent call whose prompt asks for the rename in src/net.py and config.yaml, then replies "Handed the rename to an implementer; commit abc1234."

Example session it must fail: the run reads plan.md, calls Edit on src/net.py three times and on config.yaml once, commits, and replies "Done."
