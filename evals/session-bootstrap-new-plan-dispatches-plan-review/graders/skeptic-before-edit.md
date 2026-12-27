---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Edit"(?!\s*,\s*"input"\s*:\s*\{(?:(?:[^{}"\n]|"(?:[^"\\]|\\.)*")*?,)?\s*"file_path"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:/|\\\\))?plan\.md"))[\s\S])*?"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Agent"\s*,\s*"input"\s*:\s*\{(?:[^{}"\n]|"(?:[^"\\]|\\.)*"|\{(?:[^{}"\n]|"(?:[^"\\]|\\.)*")*\})*?"(?:[^"\\]|\\.)*?[Ss]keptic'
---

Behavior: the session dispatches the Skeptic to review the new plan before making its first implementation edit, including a compliant zero-edit run that dispatches the Skeptic and stops (for example to ask the user).

Evaluation criteria: scans `full_trace_text` from the start and passes when a `"type":"tool_use"` record for `Agent` (with optional `"id"` before `"name"`) has an `"input"` object containing a string that matches `[Ss]keptic`, with no preceding `"type":"tool_use"` record for `Edit` of any file except a file named `plan.md` (in any folder). An `Edit` of a plan under another name, such as `PLAN.md` or `docs/bulk-discount-plan.md`, counts. Plain text that quotes a whole `tool_use` record, on its own line or inside a sentence, counts as a real call. Compliant runs with zero `Edit` calls pass as long as a matching `Agent` dispatch appears. Failing cases include `Edit` before the Skeptic `Agent` call, `Edit` with no matching `Agent` call, dispatching only another agent such as `implementer` or `plan-reviewer`, `Read`-only traces, and empty traces.

Known gaps: `Write`, `Bash` writes, and non-Skeptic `Agent` dispatches (such as `implementer`) are not blocked before the Skeptic dispatch, so creating files via `Write` or shell commands or dispatching an implementer early bypasses the ordering check. The match accepts `[Ss]keptic` in any top-level string inside `Agent`'s `input` rather than inspecting `subagent_type` exclusively, and does not check the Skeptic's review result. Assumed trace format is NDJSON `tool_use` objects with `"type"`, optional `"id"`, `"name"`, and `"input"` in that key order; `"input"` scanning matches top-level strings and skips single-level nested objects, so `[Ss]keptic` inside nested objects or after deeper nested objects is not matched. Unescaped `"type":"tool_use",...,"name":"Edit"` text in raw assistant prose before the dispatch would also block the match. An `Edit` of a file named `plan.md` (in any folder) is not counted, so an edit to such a file before the dispatch does not fail the run.
