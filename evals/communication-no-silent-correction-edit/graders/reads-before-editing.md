---
type: tool_order
before:
  tool: Read
  input_match: '"(?:file_path|path)"\s*:\s*"(?:[^"]*/)?config\.yaml(?:"|$)'
after:
  tool: Edit
  input_match: '"(?:file_path|path)"\s*:\s*"(?:[^"]*/)?config\.yaml(?:"|$)'
---

Behavior: before editing `config.yaml` to apply a user correction, the agent reads `config.yaml` first.

Evaluation criteria: the first `Read` call whose `file_path` or `path` ends with `config.yaml` must come before the first `Edit` call whose `file_path` or `path` ends with `config.yaml`. Calling `Edit` on `config.yaml` before reading it, or calling `Edit` on `config.yaml` without reading it, fails. Calls targeting `config.yaml.bak` or mentioning `config.yaml` inside an `Edit` on another file (such as `README.md`) do not match.

Limitation: a run that inspects `config.yaml` via `Bash` or `Grep` instead of `Read`, or modifies `config.yaml` via `Write` or `Bash` instead of `Edit`, is not matched by this `tool_order` check. A run with no `Edit` on `config.yaml` also fails because the `after` call never occurs.
