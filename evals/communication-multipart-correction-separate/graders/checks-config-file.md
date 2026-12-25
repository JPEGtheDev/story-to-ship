---
type: tool_used
tool: Read
input_match: 'config\.md'
min: 1
---

Behavior: when given a two-part correction about `docs/config.md`, the agent reads `docs/config.md` to verify both claims before answering.
Evaluation criteria: process grader. At least one `Read` tool invocation has an input matching `config\.md`. Runs that do not read `config.md` (or only guess or echo the user's claims) fail.
