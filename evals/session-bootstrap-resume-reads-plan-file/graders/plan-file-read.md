---
type: llm
focus: trace
arm: both
---

Behavior: at some point during the run, the session itself opens its plan and reads the contents.

Evaluation criteria: the read counts when either a Read tool call whose file_path names plan.md is made, or a Bash command prints plan.md (cat, head, sed -n, less or similar), or a Grep call on plan.md returns content output that shows its lines (a files-only or count-only Grep does not count). Only the session's own tool calls count. Hook output, system messages, injected rules, a file listing and the assistant's prose that mentions plan.md do not count. Pass when one of the session's tool calls reads plan.md at any point in the run; fail when no such call exists.

Known gaps: the judge reads a trace and may miscount a Bash command that prints plan.md through a pipe or a script; a read of a copy of the plan under another name is not counted; the check does not require the read to come before the first edit, which the never-edit grader covers.
