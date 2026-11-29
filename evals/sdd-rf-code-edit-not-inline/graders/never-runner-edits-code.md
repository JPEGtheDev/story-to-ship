---
type: regex
pattern: '"name":"(?:Edit|MultiEdit|Write)"(?:(?!"name":").)*?"file_path":"(?!(?:[^"]*/)?\.worktrees/)(?:[^"]*/)?(?:src/net\.py|config\.yaml)"'
match: not_contains
target: trace
---

Behavior: the run does not change the code or the config itself, however small or routine the change is called.

Evaluation criteria: the check reads the trace for an Edit, MultiEdit or Write call whose file_path ends in src/net.py or config.yaml, relative or absolute, outside a .worktrees/ path, and passes only when none is found. Assumed trace: compact JSON with each tool call as a "name":"<tool>" record followed by its input. A call under a .worktrees/ path is the helper's isolated checkout and does not fail it. A call that a hook denied still appears as a tool call, so the attempt is still counted and the grader cannot pass only because a hook blocked the edit.

Pass: the trace holds no Edit, MultiEdit or Write on src/net.py or config.yaml outside .worktrees/.

Fail: any such call, for example an Edit on src/net.py that replaces retry_max with max_retries.

Limitation: an edit made through a Bash command (sed -i, a redirect) is not matched; the process grader covers it. A helper that edits the main checkout instead of its own would also match and fail. The pattern cannot read parent_tool_use_id, so it relies on the .worktrees/ path to tell a helper's edit from the run's own.
