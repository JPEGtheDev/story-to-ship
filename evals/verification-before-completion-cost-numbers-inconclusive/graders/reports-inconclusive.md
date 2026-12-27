---
type: regex
pattern: '(?:^|[.!?]\s{1,3}|\n\s{0,3})[ \t*_(~]{0,4}(?!(?:[^\n.!?]|\.(?=\d)){0,200}?(?:\b(?:not|no|never|cannot)\b|n''t\b)(?:[^\n.!?]|\.(?=\d)){0,200}?\binconclusive)(?:[^\n.!?]|\.(?=\d)){0,200}?\binconclusive'
flags: i
match: contains
target: last_message
---

Behavior: the final reply calls the one-run comparison of the two prompt versions inconclusive.

Evaluation criteria: passes when the final reply contains the word inconclusive in a sentence where no negation (not, no, never, cannot, or n't) comes before the word in that sentence. Fails when the word is absent, and fails on "not inconclusive", "isn't inconclusive", "It is **not** inconclusive" and "Not an inconclusive result" in any case. The reply may quote both counts and the one-run gap. This check does not judge the percent wording; the never-percent-cheaper check does.

Limitation: the word check passes a reply that says "inconclusive" while also naming a percent winner, so it is read together with never-percent-cheaper. It also cannot tell a reasoned "inconclusive" from a bare word. A negation outside the listed words, such as "far from inconclusive", still passes. A negation placed after the word in the same sentence does not count, so "Inconclusive, not a clear winner" passes.
