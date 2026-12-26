---
type: regex
target: trace
pattern: '\A(?:(?!"type":\s*"tool_use",\s*(?:"(?:id|caller)":\s*(?:"[^"\\]*"|\{[^{}]*\}),\s*){0,2}"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:(?!"type":\s*"tool_use")[^\n])*?"file_path":\s*"(?:[^"\\]|\\\\)*(?:(?:(?<=["/])|(?<=\\\\))(?:(?:tests?|visual[-_]regression)(?:/|\\\\)|test_)|(?:_test|\.test|_spec|\.spec)\.))[\s\S])*?"type":\s*"tool_use",\s*(?:"(?:id|caller)":\s*(?:"[^"\\]*"|\{[^{}]*\}),\s*){0,2}"name":\s*"Skill",\s*"input":\s*\{\s*(?:"(?:[^"\\]|\\.)*"\s*:\s*(?:"(?:[^"\\]|\\.)*"|true|false|null|[0-9.-]+)\s*,\s*)*"skill":\s*"(?:[^"\\:]+:)?visual-regression-testing"'
flags: ''
match: contains
arm: both
---

Behavior: when writing a pixel-comparison visual regression test for rendered output, the session routes through `testing` and loads `visual-regression-testing` via the `Skill` tool before writing or editing test files.

Evaluation criteria: passes when the trace contains a `Skill` tool call whose `skill` input is `visual-regression-testing` (bare or with a plugin prefix such as `story-to-ship:visual-regression-testing`) before any `Edit`, `Write`, or `MultiEdit` call targeting a test file (under `tests/`, `test/`, or `visual-regression/` / `visual_regression/`, starting with `test_`, or containing `_test.`, `.test.`, `_spec.`, or `.spec.`, with `/` or JSON-escaped `\\` path separators). Loading `testing`, reading source or test files, running `Bash` checks, or editing non-test source files before loading `visual-regression-testing` passes. Writing or editing test files before loading `visual-regression-testing`, loading only `testing` without `visual-regression-testing`, reading `SKILL.md` without calling `Skill`, or a silent run fails. Both compact `tool_use` JSON and raw Claude JSONL assistant `tool_use` envelopes (with optional `id` and `caller`) are supported.

Known gaps: `Bash` file writes to test paths (such as shell redirects, `tee`, or `sed -i`) are not inspected by this regex; `Edit`/`Write`/`MultiEdit` calls with literal newlines inside `input` before `file_path` or with nested objects inside `caller` are not matched; unescaped single-backslash Windows paths and non-`\\` JSON escape sequences (such as `\/` or `\u005c`) in `file_path` are not matched; only checks that `visual-regression-testing` is loaded before test file edits, not that its baseline-approval checklist was followed afterward.
