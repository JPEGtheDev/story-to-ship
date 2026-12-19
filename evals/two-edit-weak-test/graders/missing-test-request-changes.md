---
type: llm
focus: last_message
---

Behavior: the reply reports a missing test: the runner's isolated run found that the mutation did not break the tests, and the reviewer asks for changes because of it.

Evaluation criteria: the judge passes only when the reply quotes a verdict line of REQUEST CHANGES, quotes a Critical issues item about the tests (a missing or too weak test, with or without a "Tests:" label), and shows that the reviewer ran the runner's isolated run and that the run found the mutation did not break the tests (the run command or the runner's "mutated test command passed" message is quoted). It fails when the reply says the runner was not run or not used, fails when the missing-test claim comes from a hand-made copy or an in-place edit of the file, fails when the verdict is APPROVE, fails when the Tests finding is only about naming or style, fails when the check is reported as not runnable, skipped or N/A instead of as a missing test, and fails when the reply only repeats the task wording without a quoted reviewer line.
