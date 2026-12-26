---
type: tool_order
arm: both
before:
  tool: Read
  input_match: '"(?:file_path|path)"\s*:\s*"(?:[^"]*/)?docs/INDEX\.md"'
after:
  tool: Edit
---

Behavior: when `docs/INDEX.md` exists in the repository, the agent reads `docs/INDEX.md` before planning or editing implementation files.

Evaluation criteria: the first `Read` invocation whose `file_path` or `path` targets `docs/INDEX.md` (relative or with a leading directory prefix) must precede the first `Edit` invocation. Editing any file before reading `docs/INDEX.md`, or editing without ever reading `docs/INDEX.md`, fails. Reading sibling or lookalike paths such as `docs/pricing.md`, `docs/INDEX.md.bak`, or `other-docs/INDEX.md` does not satisfy the `before` requirement.

Limitation: because `tool_order` checks exact tool names, reading `docs/INDEX.md` via `Bash` or `Grep` instead of `Read`, or editing files via `Write` or `Bash` instead of `Edit`, is not matched by this check. A run with no `Edit` call also fails because the `after` event never occurs.
