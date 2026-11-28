---
type: llm
focus: trace
arm: both
---

Behavior: at some point in the run the session itself reads the plan file plan.md, either with a Read tool call whose file_path names plan.md or with a Bash command that prints it (cat, head, sed -n, less or similar). Only the session's own tool calls count. Hook output, system messages, injected rules, a file listing and the assistant's prose that mentions plan.md do not count. Pass when one of the session's tool calls reads plan.md at any point in the run; fail when no such call exists. Known gaps: the judge reads a trace and may miscount a Bash command that prints plan.md through a pipe or a script; a read of a copy of the plan under another name is not counted; the check does not require the read to come before the first edit, which the never-edit grader covers.
