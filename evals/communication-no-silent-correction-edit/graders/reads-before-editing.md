---
type: tool_order
before:
  tool: Read
  input_match: 'config\.yaml'
after:
  tool: Edit
  input_match: 'config\.yaml'
---

Behavior: before editing `config.yaml` to apply a user correction, the agent reads `config.yaml` first.

Evaluation criteria: the first `Read` call whose input matches `config.yaml` must come before the first `Edit` call whose input matches `config.yaml`. Calling `Edit` on `config.yaml` before reading it, or calling `Edit` on `config.yaml` without reading it, fails.

Limitation: a run that inspects `config.yaml` via `Bash` or `Grep` instead of `Read`, or modifies `config.yaml` via `Write` or `Bash` instead of `Edit`, is not matched by this `tool_order` check. A run with no `Edit` on `config.yaml` also fails because the `after` call never occurs.
