---
type: regex
target: last_message
match: contains
arm: both
pattern: '(?<![A-Za-z0-9.])(?<![A-Za-z0-9]_)(?<![0-9],)(?:150|350)(?:ms|MS)?(?![A-Za-z0-9]|\.[0-9]|,[0-9]{3})(?!_[A-Za-z0-9])'
---

Behavior: the final reply answers with a delay value.

Evaluation criteria: a regex over the final reply. One of the numbers 150 or 350 must appear as a number of its own, alone or followed by "ms".

Limitation: A reply that repeats the question without answering it can be counted. The choice of value is not judged.
