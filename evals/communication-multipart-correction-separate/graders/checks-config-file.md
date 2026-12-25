---
type: tool_used
tool: Read
input_match: '"(?:file_)?path"\s*:\s*"(?:(?:[^"]*[/\\]+)?docs[/\\]+|\.[/\\]+)?config\.md"'
min: 1
---

Behavior: when given a two-part correction about `docs/config.md`, the agent reads `docs/config.md` to verify both claims before answering.
Evaluation criteria: process grader. At least one `Read` tool invocation has an input matching `"(?:file_)?path"\s*:\s*"(?:(?:[^"]*[/\\]+)?docs[/\\]+|\.[/\\]+)?config\.md"` (so `"file_path":"docs/config.md"`, `"file_path":"./docs/config.md"`, `"file_path":"/tmp/work/docs/config.md"`, and `"file_path":"config.md"` match, while `docs/other_config.md`, `other/config.md`, `docs/foo/config.md`, and `note: "config.md"` do not). Runs that do not read `config.md` (or only guess or echo the user's claims) fail.

Limitation: a run that inspects `docs/config.md` via `Bash` (for example, `cat docs/config.md`) or `Grep` instead of `Read` is not matched by this `tool_used` check.
