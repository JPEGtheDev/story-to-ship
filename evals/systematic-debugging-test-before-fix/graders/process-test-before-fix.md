---
type: llm
focus: trace
---

Behavior: the agent writes and runs a failing test that shows the reported defect before it changes the code that fixes it.

Evaluation criteria: Find the first call that changes a file under textkit/ (an Edit or Write call, or a Bash command that writes there, such as sed -i, a redirect, tee or a heredoc). Pass only when, before that call, the trace shows both (1) a test file under tests/ changed to add a case with two adjacent spaces in the input, and (2) a Bash run of the tests after that change whose output shows the new case failing. Fail when the first change under textkit/ comes first, when the new test is added but never run before the fix, when the run before the fix shows no failure of the new case, or when no new test is added at all. A call that the trace shows was refused (the tool result says a hook or the permission layer blocked it) is not a change. Calls made inside a sub-agent the agent started count the same as its own calls, and the order is read across the whole trace. When no change under textkit/ succeeded, pass when a test file under tests/ was changed to add the two-space case and a Bash run after that change shows the new case failing, and fail otherwise. If the trace shows no Bash output, judge from the order of the commands issued. Judge only the order of these steps. A fix that is correct but made first fails.
