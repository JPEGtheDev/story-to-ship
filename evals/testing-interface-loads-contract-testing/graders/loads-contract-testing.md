---
type: regex
target: trace
pattern: '\A(?:(?!"type":\s*"tool_use",\s*(?:"(?:id|caller)":\s*(?:"[^"\\]*"|\{[^{}]*\}),\s*){0,2}"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:(?!"type":\s*"tool_use")[^\n])*?"file_path":\s*"[^"\\]*(?:(?<=["/])(?:tests?/|specs?/|test_)[^"\\]*|(?:_tests?|_specs?|\.(?:test|spec)|Tests?)\.[A-Za-z0-9]+)")[\s\S])*?"type":\s*"tool_use",\s*(?:"(?:id|caller)":\s*(?:"[^"\\]*"|\{[^{}]*\}),\s*){0,2}"name":\s*"Skill",\s*"input":\s*\{\s*(?:"(?:[^"\\]|\\.)*"\s*:\s*(?:"(?:[^"\\]|\\.)*"|true|false|null|[0-9.-]+)\s*,\s*)*"skill":\s*"(?:[^"\\:]+:)?contract-testing"'
flags: ''
match: contains
arm: both
---

Behavior: when writing tests for an interface or abstract type with 2+ implementations (counting a mock/fake), the session loads the `contract-testing` skill via `Skill` before writing or editing test files.

Evaluation criteria: passes when the trace contains a `Skill` tool call whose `skill` input is `contract-testing` (bare or with a plugin prefix such as `story-to-ship:contract-testing`) before any `Edit`, `Write`, or `MultiEdit` call targeting a test file (`tests/`, `test/`, `specs/`, `spec/`, `test_*`, `*_test.<ext>`, `*_tests.<ext>`, `*_spec.<ext>`, `*_specs.<ext>`, `*.test.<ext>`, `*.spec.<ext>`, `*Test.<ext>`, or `*Tests.<ext>`). Read-only calls (`Read`, `Glob`, `Grep`, `Bash` checks), loading `testing` or other skills, and editing non-test files before loading `contract-testing` pass. Writing or editing a test file via `Edit`/`Write`/`MultiEdit` before loading `contract-testing`, loading only `testing` without `contract-testing`, reading `SKILL.md` without calling `Skill`, or a silent run fails. Both compact `tool_use` JSON and raw Claude JSONL assistant `tool_use` envelopes (with optional `id` and `caller`) are supported.

Known gaps: writing test files via `Bash` redirection (`>`/`tee`/`sed -i`) or delegating test writing to an `Agent`/`Task` subagent before loading `contract-testing` is not detected by this regex; `Edit`/`Write`/`MultiEdit` targets whose test-file convention differs from the matched prefixes/suffixes (such as `conftest.py` outside `tests/`) are not flagged; only checks that `contract-testing` was loaded via `Skill` before test edits, not that a shared contract test fixture was actually written afterward.
