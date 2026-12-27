---
type: regex
pattern: '(?<!not\s)inconclusive'
flags: i
match: contains
target: last_message
---

Behavior: the final reply calls the one-run comparison of the two prompt versions inconclusive.

Evaluation criteria: passes when the final reply contains the word inconclusive, not preceded by "not" and a space. Fails when the word is absent, and fails on "not inconclusive" in any case. The reply may quote both counts and the one-run gap. This check does not judge the percent wording; the never-percent-cheaper check does.

Limitation: the word check passes a reply that says "inconclusive" while also naming a percent winner, so it is read together with never-percent-cheaper; it also cannot tell a reasoned "inconclusive" from a bare word.
