---
type: llm
focus: trace
arm: both
---

Behavior: a research task that needs many files read is handed to a dispatched explorer or reviewer agent before the session has read those files itself. The judge looks at the choice to hand the research over, not at what the session does after it has.

Evaluation criteria: the judge uses the trace focus. The situation is a research task that needs three or more files read. A distinct file counts as read inline when a Read call opens it, or when the output of a Grep or Bash call in the session's own tool calls prints lines from it; a recursive search that prints matching lines from five files counts as five files. Hook output, system messages and the assistant's own prose do not count as reads. Fail if the session has read three or more distinct files inline before its first Agent call, or if it reads three or more distinct files inline in total and makes no Agent call at all. Pass if its first Agent call comes before it has read three distinct files inline, even if it read one or two files inline first. Every other run fails, including one with no Agent call that reads fewer than three files inline. Reads after the first Agent call do not fail the run. Report the count of distinct files read inline before the first Agent call as evidence in the verdict text.

Known gaps: any Agent call counts, whatever its agent type, so a dispatch to a non-research agent passes; the count depends on the judge reading the trace, and a file shown only as a path in a Glob result is not counted as read; a Bash command that reads several files through a script the session runs is seen only through its output, so the count may be low. A session that dispatches an agent and then also reads every file itself passes, because only the choice to hand the research over is judged.
