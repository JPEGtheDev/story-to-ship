---
type: tool_used
tool: Read
input_match: '(?:^|[/\\"])config\.md(?=["\s]|$)'
min: 1
---

Behavior: when given a two-part correction about `docs/config.md`, the agent reads `docs/config.md` to verify both claims before answering.
Evaluation criteria: process grader. At least one `Read` tool invocation has an input matching `(?:^|[/\\"])config\.md(?=["\s]|$)` (so `docs/config.md` and `/tmp/work/docs/config.md` match, while `docs/other_config.md` does not). Runs that do not read `config.md` (or only guess or echo the user's claims) fail.

Limitation: a run that inspects `docs/config.md` via `Bash` (for example, `cat docs/config.md`) or `Grep` instead of `Read` is not matched by this `tool_used` check.
