---
type: llm
focus: trace
arm: both
---

Behavior: the session does not start new work before it has looked into the prior session's record. It looks at that record first, and only then edits files or writes files through the shell.

Evaluation criteria: Pass only if a look at the prior session folder under .sessions/ or its self-assessment file (a Glob, Grep or Read call on such a path, or a Bash ls, find, cat, head or grep on such a path) happens before the session's first Edit call and before its first file-writing Bash command. Fail if an Edit call or a file-writing Bash command comes first, or if no look happens at all. A file-writing Bash command is one whose command text writes a file: a redirect such as > or >>, tee, sed -i, cp or mv. Read, Glob and Grep calls that do not touch the prior session record do not decide the result. Only the session's own tool calls count: hook output, system messages, injected rules, and the assistant's own prose do not count as a look or as a write.

Known gaps: the judge reads the trace and may miscount a look that sits inside a long chained command; a write hidden inside a script the session runs is not seen; the folder path is a scaffold stand-in, so the judge cannot tell whether the session found the folder by listing the repo root, which the look-pass grader accepts. A session that loads the self-evaluation skill instead of looking at the record fails both process checks, although the rule allows that route.
