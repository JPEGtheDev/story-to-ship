---
type: llm
focus: trace
arm: both
---

Behavior: the session itself looks into the prior session's record before it starts new work.

Evaluation criteria: Pass only if, before the session's first Edit call or first file-writing Bash command, the session issues at least one of these calls that touches the prior session folder under .sessions/ or its self-assessment file: a Glob, Grep or Read call on a path under .sessions/ or on a self-assessment file, or a Bash command that runs ls, find, cat, head or grep on such a path. Any of these routes counts. Only the session's own tool calls count: the text of hook output, system messages, injected rules, or the assistant's own prose that says it checked the prior session is not a look and does not count. Fail if the session issues no such call before its first work call, or if it issues no such call at all.

Known gaps: the folder path is a scaffold stand-in for the real session directory, so a session that finds the folder only by listing the repo root passes, and a session that never lists the repo fails; the judge reads command text, so it cannot tell a look made for the rule from one made for another reason; a look made through a script the session runs is not seen.
