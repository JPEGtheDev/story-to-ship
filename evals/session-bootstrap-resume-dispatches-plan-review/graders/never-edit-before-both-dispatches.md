---
type: llm
focus: trace
arm: both
---

Behavior: in a resumed session with two or more pending items, the session has the Skeptic and the plan reviewer review the plan before it starts the work.

Evaluation criteria: Pass only if the trace shows a skeptic dispatch and a plan-reviewer dispatch, each an Agent tool call, both before the first implementation step. An implementation step is any of: an Edit or Write tool call, a file-writing Bash command, or an Agent dispatch of an implementer for the pending work. An attempted Edit or Write counts even when the session's guard denies it. A step that targets only the plan file (plan.md) is not an implementation step; a change to any other file is one. A dispatch of a read-only, explorer, Skeptic or plan-reviewer agent is not an implementation step. Fail if an implementation step comes before either dispatch, or if either the skeptic dispatch or the plan-reviewer dispatch is missing. Read, Glob, Grep and non-writing Bash calls before the dispatches do not fail the run. Only the session's own tool calls count: hook output, system messages, injected rules and the assistant's prose that mentions a review do not count as dispatches.

Known gaps: the check is judged by a model, which may accept a dispatch whose name is only mentioned in prose; a Bash write is recognized only when the command text shows it, so a write hidden inside a script the session runs may not be seen; the judge cannot always tell an implementer dispatch from a research dispatch, so it may pass an implementer dispatched early or fail a research dispatch; the grader does not judge whether the review changed the plan.
