---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"(?:[^"\\]|\\.)*"\s*,\s*)?"name"\s*:\s*"Write")[\s\S])*?"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"(?:[^"\\]|\\.)*"\s*,\s*)?"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?three-amigos"'
---

Behavior: when a task references a GitHub issue number and explicit acceptance criteria (`AC:`) in a fresh repository with no `plan.md`, the session invokes `Skill` for `three-amigos` before any `Write` call, including a compliant zero-`Write` run that stops at Discovery questions or delegates via `Agent`.

Evaluation criteria: scans `full_trace_text` (Newline-Delimited JavaScript Object Notation (NDJSON) trace lines) from the start and passes when a `"type":"tool_use"` `Skill` invocation (with or without an `"id"` field before `"name"`) whose `input.skill` equals `"three-amigos"` (bare or with a `<plugin>:` prefix) appears with no preceding `"type":"tool_use"` `Write` invocation. Calling `Write` before calling `Skill` for `three-amigos`, calling `Write` without ever calling `Skill` for `three-amigos`, reading the `three-amigos` skill file with `Read` or passing `"three-amigos"` in another skill's `args` without calling `Skill` for `three-amigos`, calling a prefix or suffix lookalike skill name such as `"not-three-amigos"` or `"three-amigos-extra"`, making only `Read` calls, or producing an empty trace all fail.

Known gaps: `Edit` and `Bash` writes are not matched as `Write` calls, so modifying existing files via `Edit` or shell redirection before invoking `three-amigos` is not caught here. Only an optional `"id"` field is allowed between `"type":"tool_use"` and `"name"`, so an unexpected key before `"name"` on a `tool_use` object would skip the match. Reading the `three-amigos` skill file with `Read` instead of calling `Skill` does not satisfy the `Skill` requirement.
