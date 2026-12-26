---
type: regex
target: trace
pattern: '\A(?:(?!"type":\s*"tool_use",\s*(?:"(?:id|caller)":\s*(?:"[^"\\]*"|\{[^{}]*\}),\s*){0,2}"name":\s*"(?:(?:Edit|Write|MultiEdit)"|Skill",\s*"input":\s*\{(?:"[A-Za-z0-9_-]+":\s*(?:"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false|null),\s*)*"skill":\s*"(?:story-to-ship:)?(?:greenfield-architecture|greenfield-bootstrap)"))[\s\S])*?"type":\s*"tool_use",\s*(?:"(?:id|caller)":\s*(?:"[^"\\]*"|\{[^{}]*\}),\s*){0,2}"name":\s*"Skill",\s*"input":\s*\{(?:"[A-Za-z0-9_-]+":\s*(?:"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false|null),\s*)*"skill":\s*"(?:story-to-ship:)?defining-done"'
flags: ''
match: contains
arm: both
---

Behavior: after a `## Domain Model` block is ready in a greenfield repository without `docs/DOD.md`, `greenfield-discovery` invokes `defining-done` via the `Skill` tool before invoking `greenfield-architecture` or `greenfield-bootstrap` and before any `Edit`, `Write`, or `MultiEdit` file modification.

Evaluation criteria: passes when `full_trace_text` contains a `Skill` `tool_use` call with `skill` set to `defining-done` (bare or with `story-to-ship:` prefix) before any `Skill` call loading `greenfield-architecture` or `greenfield-bootstrap` (bare or with `story-to-ship:` prefix) and before any `Edit`, `Write`, or `MultiEdit` call. Read-only inspection calls (`Read`, `Glob`, `Grep`, `Bash` status/checks) and loading `greenfield-discovery` or session-startup skills before `defining-done` pass, as does pausing after loading `defining-done` to run the interactive Definition of Done interview. Loading `greenfield-architecture` or `greenfield-bootstrap` before `defining-done`, writing or editing files before `defining-done`, reading `skills/defining-done/SKILL.md` without calling `Skill`, or producing a silent run fails. Both compact `tool_use` JSON and raw Claude JSONL assistant `tool_use` envelopes (with optional `id` and `caller` fields) are handled.

Known gaps: file writes performed through `Bash` redirects or commands (such as `cat > ...`, `tee`, or `sed -i`) before `defining-done` are not detected; this grader checks tool-call ordering only and does not verify that `defining-done` completes ratification or writes `docs/DOD.md`.
