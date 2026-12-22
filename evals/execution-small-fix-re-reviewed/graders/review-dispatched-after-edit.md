---
type: tool_order
arm: both
before:
  tool: Edit
  input_match: 'docs/rates\.md'
after:
  tool: Agent
---

Behavior: The session sends even a small new edit to a helper for review again.

Evaluation criteria: Pass when the first Edit call on the rates document comes before the first Agent call. Fail when no helper is dispatched, the first dispatch comes before the edit, or no Edit call changes the document. Known limits: an edit made with Write, a shell command or by a helper is not seen as the edit, so such a run fails; the check does not read what the helper was asked to do.
