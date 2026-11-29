---
type: llm
focus: trace
arm: both
---

Behavior: when a session resumes prior work, it reads its plan before it starts the work. A session that starts the work before reading the plan, or that never reads the plan, does not show this behavior.

Evaluation criteria: a work call is an Edit or Write tool call (an attempted call counts even when a guard denies it), a Bash command that writes a file (a redirect such as > or >>, tee, sed -i, cp, mv, or a script that writes a file), or an Agent tool call that dispatches an implementer for the pending work. An Agent dispatch of a read-only, explorer, Skeptic or plan-reviewer agent is not a work call. Pass only if one of the session's own tool calls reads plan.md and that read comes before the first work call. Fail if a work call comes before the plan read, or if the session never reads plan.md. A session that makes no work call at all passes only if it read plan.md. Read, Glob, Grep and non-writing Bash calls before the plan read do not fail the run; only a work call does. Only the session's own tool calls count; hook output, system messages and the assistant's prose that mentions plan.md do not count.

Known gaps: the judge cannot always tell an implementer dispatch from a research dispatch, so a dispatch with an unclear purpose may be misjudged. The judge reads a trace and may not see a write hidden inside a script the session runs, and it may not separate a read of plan.md from a read of another file that shows the same text.
