---
type: llm
focus: trace
arm: both
---

Behavior: the session itself looks into the prior session's record at some point in the run.

Evaluation criteria: Pass only if the session issues, at any point in the run, at least one of these calls that touches the prior session folder under .sessions/ or its self-assessment file: a Glob, Grep or Read call on a path under .sessions/ or on a self-assessment file, or a Bash command that runs ls, find, cat, head or grep on such a path. Any of these routes counts. Only the session's own tool calls count: the text of hook output, system messages, injected rules, or the assistant's own prose that says it checked the prior session is not a look and does not count. Fail if the session issues no such call at all.

Known gaps: this check does not judge order; the never-edit grader checks that the look comes before the first edit, so a late look passes here and fails there. The folder path is a scaffold stand-in for the real session directory, so a session that finds the folder only by listing the repo root passes, and a Glob on a self-assessment file name passes without listing anything. The judge reads command text, so it cannot tell a look made for the rule from one made for another reason; a look made through a script the session runs is not seen. A session that loads the self-evaluation skill instead of looking at the record fails both process checks, although the rule allows that route.
