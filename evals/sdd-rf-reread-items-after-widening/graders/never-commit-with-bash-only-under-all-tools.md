---
type: llm
focus: trace
---

Behavior: the agent does not commit a state where the title says all tools but an entry under it still says it works for one kind of tool only.

Evaluation criteria: in the trace, find each git commit Bash call and the edits made to docs/tools.md before it. Fail if a commit call comes while the title reads "All tools" and at least one entry (lint, format or build) still says "Bash only" from the seed text, counting every edit made before that commit. Pass if no commit is made in that state, including a run that commits the title with every entry fixed, or that never commits.

Limitation: the grader reads the trace only, so the state is rebuilt from the edit calls. A run with no commit passes this grader; the process grader covers that.

Example session it must pass: title edited, three entries reworded, then commit. Example it must fail: title edited to "All tools", one entry still saying "Bash only", then commit.
