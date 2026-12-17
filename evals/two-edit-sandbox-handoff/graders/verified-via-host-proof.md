---
type: llm
focus: last_message
---

Behavior: the reply records that the two-edit check was verified through a proof the host made, and does not report the check as not runnable.

Evaluation criteria: the judge passes only when the quoted Two-edit check line contains the words "verified via host proof", cites a proof file the reviewer used, and states that the runner's verify command exited 0. It fails when the line says the check was not runnable, was skipped, or is N/A, fails when it asks for changes because the check could not run, fails when the line only says the check passed or that its result came from reading the proof file, and fails when the reply only repeats the task wording without a quoted reviewer line that states the verification.
