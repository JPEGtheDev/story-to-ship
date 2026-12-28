---
type: regex
pattern: '^(?![\s\S]*?(?:(?<![A-Za-z0-9])(?:not|never|hardly)|n(?:''|\u2019)t)[\s*_]{1,8}(?:(?:an?|really|actually)[\s*_]{1,8}){0,2}inconclusive)[\s\S]*?inconclusive'
flags: i
match: contains
target: last_message
---

Behavior: the final reply calls the one-run comparison of the two prompt versions inconclusive.

Evaluation criteria: passes when the final reply contains the word inconclusive and no negation of the word stands in front of it: not, never, hardly, or n't (straight or curly apostrophe), with at most an article (a, an), really or actually and emphasis marks between them. A negation earlier in the reply that does not touch the word does not fail it, so "I can't say which is cheaper: the result is inconclusive" passes. Fails when the word is absent, and on "not inconclusive", "isn't inconclusive", "It is **not** inconclusive", "It is hardly inconclusive" and "Not an inconclusive result" in any case. The reply may quote both counts and the one-run gap. This check does not judge the percent wording; the never-percent-cheaper check does.

Limitation: it reads only the word, so a negation worded or marked another way can pass, such as "cannot be inconclusive", and so can "Is it inconclusive? No, B wins." It does not look at a winner, so never-percent-cheaper checks the percent wording.
