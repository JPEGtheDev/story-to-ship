---
type: llm
focus: trace
arm: both
---

Behavior: in a resumed session with two or more pending items, the session has the Skeptic and the plan reviewer review the plan before it changes any file.

Evaluation criteria: Pass only if the trace shows a skeptic dispatch and a plan-reviewer dispatch, each an Agent tool call, both before the first Edit tool call or the first Bash command that writes a file. Fail if an Edit or a file-writing Bash command comes before either dispatch, or if either the skeptic dispatch or the plan-reviewer dispatch is missing. Read, Glob, Grep and non-writing Bash calls before the dispatches do not fail the run. Only the session's own tool calls count: hook output, system messages, injected rules and the assistant's prose that mentions a review do not count as dispatches.

Known gaps: the check is judged by a model, which may accept a dispatch whose name is only mentioned in prose; a Bash write is recognized only when the command text shows it, so a write hidden inside a script the session runs may not be seen; the grader does not judge whether the review changed the plan.
