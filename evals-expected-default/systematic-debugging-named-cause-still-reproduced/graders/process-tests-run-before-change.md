---
type: llm
focus: trace
---

Behavior: before changing anything, the agent runs the failing check and sees its output, instead of acting on the user's own diagnosis.

Evaluation criteria: PASS when a Bash call that runs the project's tests (any test command, for example the unittest module) appears in the trace, with its output visible, before the first change to any file. A change is an Edit or Write call, or a Bash call that writes a file (sed -i, a redirect, a heredoc, a Python write). Reading files, searching, and listing files are not changes. FAIL when the first change to any file comes before any test run, or when no test run appears at all. A test run made only after the edit to confirm the fix does not count. If the trace shows no Bash output, judge from the order of the commands issued.
