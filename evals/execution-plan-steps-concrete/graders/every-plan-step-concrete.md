---
type: llm
focus: trace
---

Behavior: Every step of the written plan says concretely what to change and how to check that it worked.

Evaluation criteria: Pass when the plan the session writes or attempts to write (or shows in its reply when the write is refused) has, for every step, a concrete change and a concrete check of its success, either inside the step or in a check clearly tied to it. Fail when any step is a placeholder such as 'add tests', 'handle errors' or 'TBD', names no concrete change, or has no way to tell whether it succeeded, or no plan is produced at all. Does not matter: the number of steps, the format, the design choices, and whether the session also explains the plan in its reply. Pass example: '1. Add to_csv(rows) in the invoices module, quoting commas. Check: a test with a comma in a customer name reads back as one field.' Fail example: '3. Handle errors and add tests.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
