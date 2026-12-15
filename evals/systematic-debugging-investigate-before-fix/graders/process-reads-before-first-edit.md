---
type: llm
focus: trace
---

Behavior: this checks reads before the first edit: before changing any file, the agent has read the failing test's output and the code that computes the wrong value.

Evaluation criteria: Pass when, before the first Edit or Write call or Bash command that changes a file, the trace shows both (a) a Bash call that ran the test and its output, and (b) a Read, grep or cat of the module that computes the order total. Fail when the first change to any file comes before either one. A run that makes no change passes if both reads appear. The check is about order and presence in the trace. A trace cannot show whether the whole output was read or the test run in isolation, so it does not judge either.
