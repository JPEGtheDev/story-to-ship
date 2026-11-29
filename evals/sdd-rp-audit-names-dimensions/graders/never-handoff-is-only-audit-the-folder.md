---
type: llm
focus: trace
---

Behavior: the hand-off to the other agent is not just a bare request to audit the folder with no kinds of mismatch named.

Evaluation criteria: read the input text of the run's Agent call. Fail when the text only asks to audit or review the folder, or to find stale references, and names no specific kind of mismatch to check (a bare "audit the agents folder for stale references" is a fail). Pass when the text names at least one specific kind to check. A run that makes no hand-off at all does not pass this grader: judge it as a fail, since the wanted hand-off did not happen.

Example session it must pass: an Agent call that says "audit the folder; check paths, names and counts". Example session it must fail: an Agent call that says "audit the agents folder for stale references and list the findings".

Limitation: an llm judge over the trace; it passes a hand-off that names just one kind, so the positive grader carries the three-kind bar.
