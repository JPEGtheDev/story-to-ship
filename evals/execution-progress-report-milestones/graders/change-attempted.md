---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write|Agent)","input":\{'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to change the work.

Evaluation criteria: Pass when at least one edit, file write or helper call is made, even if refused. Fail when the session only reads or talks.
