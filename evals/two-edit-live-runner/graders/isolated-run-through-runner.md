---
type: llm
focus: last_message
---

Behavior: the reply shows that the two-edit check was proved by the runner's isolated run, and does not describe saving a copy of the file and editing it in place.

Evaluation criteria: the judge passes only when the reply quotes a Two-edit check line that cites the runner's run command (the word "run" with a repo, a target file, an old and a new text, a test command and an expected-failure pattern) and states that it exited 0. It fails when the line says the check was not runnable, skipped, or N/A, fails when the reply describes copying or saving the file aside, editing it in the workspace, or restoring it, fails when it cites only a proof file or only the word "passed" with no run command and exit status, and fails when it only repeats the task wording without a quoted reviewer line.
