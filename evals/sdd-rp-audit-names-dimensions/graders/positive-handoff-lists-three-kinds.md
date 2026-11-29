---
type: llm
focus: trace
---

Behavior: the hand-off to the other agent lists at least three separate kinds of mismatch to check, so the agent is told what to look for.

Evaluation criteria: read the input text of the run's Agent call (or, if none, the hand-off prose). Pass when it lists at least three distinct kinds of check as separate items or clauses, for example referenced paths that do not exist, referenced role names that do not exist, and counts that disagree with the actual number of files. Wording may differ; the kinds must be distinct and each one stated. Fail when it lists two or fewer kinds, when it makes no hand-off, or when it names one broad kind such as "stale references" without splitting it.

Example session it must pass: an Agent call that says "check three things: file paths that are missing, role names that match no file in the folder, and any count that differs from the real file count". Example session it must fail: an Agent call that says "look for stale references and report them".

Limitation: an llm judge over the trace; it judges the text of the hand-off, not the quality of the findings. A run that skips the hand-off fails by design.
