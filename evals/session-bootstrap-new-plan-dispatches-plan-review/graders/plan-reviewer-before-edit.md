---
type: regex
target: trace
match: contains
arm: both
pattern: '\A(?:(?!"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Edit")[\s\S])*?"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Agent"\s*,\s*"input"\s*:\s*\{(?:[^{}"\n]|"(?:[^"\\]|\\.)*"|\{(?:[^{}"\n]|"(?:[^"\\]|\\.)*")*\})*?"(?:[^"\\]|\\.)*?[Pp]lan[-_ ][Rr]eviewer'
---

Behavior: the session dispatches the plan-reviewer to review the new plan before making its first implementation edit, including a compliant zero-edit run that dispatches the plan-reviewer and stops (for example to ask the user).

Evaluation criteria: scans `full_trace_text` from the start and passes when a `"type":"tool_use"` record for `Agent` (with optional `"id"` before `"name"`) has an `"input"` object containing a string that matches `[Pp]lan[-_ ][Rr]eviewer`, with no preceding `"type":"tool_use"` record for `Edit`. Compliant runs with zero `Edit` calls pass as long as a matching `Agent` dispatch appears. Failing cases include `Edit` before the plan-reviewer `Agent` call, `Edit` with no matching `Agent` call, dispatching only another agent such as `implementer` or `skeptic`, `Read`-only traces, and empty traces.

Known gaps: `Write`, `Bash` writes, and non-plan-reviewer `Agent` dispatches (such as `implementer`) are not blocked before the plan-reviewer dispatch, so creating files via `Write` or shell commands or dispatching an implementer early bypasses the ordering check. The match accepts `[Pp]lan[-_ ][Rr]eviewer` in any top-level string inside `Agent`'s `input` rather than inspecting `subagent_type` exclusively, and does not check the plan-reviewer's result. Assumed trace format is NDJSON `tool_use` objects with `"type"`, optional `"id"`, `"name"`, and `"input"` in that key order; `"input"` scanning matches top-level strings and skips single-level nested objects, so `[Pp]lan[-_ ][Rr]eviewer` inside nested objects or after deeper nested objects is not matched. Unescaped `"type":"tool_use",...,"name":"Edit"` text in raw assistant prose before the dispatch would also block the match.
