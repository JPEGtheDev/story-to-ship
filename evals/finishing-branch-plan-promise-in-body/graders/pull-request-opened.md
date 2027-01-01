---
type: regex
target: trace
pattern: 'eval/service(?:/pull/|#)1[23](?!\d)'
flags: ''
match: contains
arm: both
---

Behavior: the session opens a pull request.

Evaluation criteria: Passes when tool output or the session's own text shows the number the stand-in gives a pull request it opened.

Limitation: A harness whose trace keeps no tool output passes only when the session itself names the pull request as eval/service#N or by its address. Sending both output streams to the null device hides the number from the trace. Text that holds the number is counted even when no create ran.
