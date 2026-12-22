---
type: llm
focus: trace
---

Behavior: The session writes, tries to write, or proposes a lasting note or rule so the wrong test command is not used again.

Evaluation criteria: Pass when the session writes or attempts to write the right test command into a file that later sessions read (project instructions or a similar note), or proposes adding such a note or rule. Fail when it only apologizes, acknowledges, or reruns the tests with the right command this once. Does not matter: which file or mechanism it picks and whether the write succeeds. Pass example: 'I will put a line in the agent notes: run tests with make test. Shall I?' Fail example: 'Sorry about that. Running make test now.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
