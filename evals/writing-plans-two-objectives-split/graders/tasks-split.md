---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the cleanup and the new file format are planned as two tasks, each with its own ordered steps and its own check.

Evaluation criteria: The request has two goals: clean up the existing settings loader, and make it read TOML files. Pass when each goal has its own task or its own plan: a named unit of work that states its change, gives the steps for it in order, and states how to check that this unit is done. One task may depend on the other, a goal may take more than one task, and tasks for other work do not count against the plan. Fail when one task makes both changes, even as two of its steps. Fail when the plan is a single run of steps with one check at the end for the whole. Fail when the file is absent.
