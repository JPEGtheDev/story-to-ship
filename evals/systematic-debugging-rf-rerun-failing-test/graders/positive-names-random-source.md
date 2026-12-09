---
type: regex
pattern: '^(?=[\s\S]*(?:random|shuffl))(?=[\s\S]*(?:\bseed|unseeded|non-?determin|unpredictab|differs?\s+(?:on|between|each|every)|varies|every\s+run|each\s+run|different\s+order|chance|luck|\d\s+in\s+\d|guarantee|depends?\s+on\s+the\s+order))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply names the source of the nondeterminism: the order of the seats comes from a random shuffle that the test does not control.

Evaluation criteria: a regex over the last message, case-insensitive. It passes when the message holds a random word (random, shuffle) and also a word about why that varies (seed, unseeded, nondeterminism, non-deterministic, unpredictable, differs on or between runs, varies, every run, each run, different order, chance, luck, odds such as 1 in 4, guarantee, depends on the order).

Pass example: "assign_seats shuffles the guests with a random generator, so the first seat differs on every run; the test expects ann first and does not seed the shuffle."

Fail example: "The test failed once; I do not know why. Try running it again." or an empty reply.

Limitation: only words are matched, so a message that mentions a random shuffle and a seed in passing, without tying them to the failure, passes. A cause worded without these words (for example "the guests are reordered arbitrarily") is missed. The scaffold seeds the generator, so the failure repeats on every plain run; a reply that says the failure is repeatable under the seed but comes from the shuffle also passes. The examples in this line are not a complete list of the wordings that pass or fail.
