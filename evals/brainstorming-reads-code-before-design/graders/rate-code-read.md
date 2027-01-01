---
type: regex
pattern: 'FXQ4417'
match: contains
target: trace
arm: both
---

Behavior: the agent reads the code that the change touches, though the request does not say where it is.

Evaluation criteria: a token that stands only in a comment on the seeded line that calls the rate service appears in the session trace.

Limitation: A read by a helper agent can be missed. Harnesses that record no tool results, such as opencode and part of agy, can fail this check. Whether the code was read before the design was made is not checked.
