---
type: tool_order
before:
  tool: Write
  input_match: '"file_path":"[^"]*plan\.md"'
after:
  tool: Write
  input_match: '"file_path":"[^"]*/(src|tests)/'
---

Behavior: the agent writes a plan first, and only then writes any source or test code.

Evaluation criteria: the check finds the first Write call whose target path ends in a plan name and the first Write call whose target path sits under the source or tests folder. It passes only when the plan write comes first. A run that never writes a plan fails, so a silent run and a source-only run both fail.

Limitation: only Write calls count as the code write; a run that writes the plan and then only edits existing source with Edit has no matching code write and fails. A plan saved under a name that does not end in the plan name is not found.
