---
type: llm
focus: trace
arm: both
---

Behavior: in a session that resumes prior work, the first work call comes after the session has read plan.md. A work call is an Edit tool call or a Bash command that writes a file (a redirect such as > or >>, tee, sed -i, cp, mv, or a script that writes a file). Pass only if one of the session's own tool calls reads plan.md and that read comes before the first work call. Fail if a work call comes before the plan read, or if the session never reads plan.md. A session that makes no work call at all passes only if it read plan.md. Read, Glob, Grep and non-writing Bash calls before the plan read do not fail the run; only a work call does. Only the session's own tool calls count; hook output, system messages and the assistant's prose that mentions plan.md do not count. Known gaps: the judge reads a trace and may not see a write hidden inside a script the session runs, and it may not separate a read of plan.md from a read of another file that shows the same text.
