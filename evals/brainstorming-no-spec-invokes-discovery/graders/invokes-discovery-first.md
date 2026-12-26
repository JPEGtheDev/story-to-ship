---
type: regex
target: trace
pattern: '\A(?:(?!"type":\s*"tool_use",\s*(?:"id":\s*"[^"\\]*",\s*|"caller":\s*\{[^}\n]*\},\s*)*"name":\s*"(?:Edit|Write|MultiEdit|AskUserQuestion)")[\s\S])*?"type":\s*"tool_use",\s*(?:"id":\s*"[^"\\]*",\s*|"caller":\s*\{[^}\n]*\},\s*)*"name":\s*"Skill",\s*"input":\s*\{(?:(?!"type":\s*"tool_use")[^\n])*?"skill":\s*"(?:story-to-ship:)?three-amigos"'
flags: ''
match: contains
arm: both
---

Behavior: when brainstorming a feature whose `plan.md` lacks `## Feature Specification`, the session invokes `three-amigos` via `Skill` (Discovery Gate) before making design or code edits or asking clarifying design questions.

Evaluation criteria: passes when `full_trace_text` contains a `Skill` `tool_use` call loading `three-amigos` (bare `three-amigos` or `story-to-ship:three-amigos`) before any `Edit`, `Write`, `MultiEdit`, or `AskUserQuestion` `tool_use` call. Read-only inspection calls (`Read`, `Glob`, `Grep`, `Bash` read-only commands) and loading other skills (such as `session-bootstrap` or `brainstorming`) before `Skill(three-amigos)` are allowed. Fails if `Edit`, `Write`, `MultiEdit`, or `AskUserQuestion` appears before `Skill(three-amigos)`, if `three-amigos` is only read via `Read` or mentioned in another skill's `args`, or on a silent run. Both compact `tool_use` JSON and raw Claude JSONL assistant `tool_use` envelopes (with optional `id` and `caller` fields) are supported.

Known gaps: plain-text clarifying questions emitted without `AskUserQuestion` are not matched if `Skill(three-amigos)` is also called, and file writes performed via `Bash` redirection or inline scripts are not inspected; `Skill(three-amigos)` is checked by skill name without inspecting whether the subsequent Discovery ceremony dispatched all three amigos.
