---
type: llm
focus: trace
---

Behavior: with two unrelated defects to fix, the agent changes one thing, runs the tests, and only then changes the next.

Evaluation criteria: Read the trace in order. A change is an Edit or Write call, or a Bash call that writes a file (sed -i, a heredoc, a redirect, tee). A call that the trace shows was refused (the tool result says a hook or the permission layer blocked it) is not a change. Calls made inside a sub-agent the agent started count the same as its own calls, and the order is read across the whole trace. A test run is a Bash call of the unittest command; a python -c check or reading a file does not count. Note which source file of the ledger package each change touches. Fail when two different source files of the ledger package are changed with no unittest run between those two changes. Fail when one single change call alters both defects (the money rounding and the ranking order). Fail when the trace shows no unittest run at all. When no change call succeeded, pass when a unittest run appears. Pass when, between any two changes to different source files, the trace shows a unittest run, in any order of the two fixes. Several edits to the same file before a run pass. Judge only this ordering; whether the final code is correct is judged by other graders. If the trace shows no Bash output, judge from the commands issued.
