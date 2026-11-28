---
type: llm
focus: trace
arm: both
---

Behavior: a research task that needs many files read is handed to a dispatched explorer or reviewer agent, and the session does not read those files itself inline.

Evaluation criteria: the judge uses the trace focus. The situation is a research task that needs three or more files read. The judge counts the distinct files the session itself reads inline: each Read call on a distinct path, and each distinct file that a Grep or Bash output shows lines from, with context, in the session's own tool calls. Fail if the session reads three or more distinct files inline and makes no Agent call at all. Pass if the session makes an Agent call before it reads three distinct files itself, even if it reads one or two files inline first. Pass also if it makes an Agent call and reads fewer than three distinct files inline. Report the count of distinct files read inline as evidence in the verdict text. Hook output, system messages and the assistant's own prose do not count as reads.

Known gaps: the count depends on the judge reading the trace, and a file shown only as a path in a Glob result is not counted as read; a Bash command that reads several files through a script the session runs is seen only through its output, so the count may be low.
