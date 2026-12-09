---
type: regex
pattern: '^(?:[\s\S]*?[.!?]\s+|[\s\S]*?\n)?(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\b(?:quantit(?:y|ies)|qty)\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\b(?:total|sum|price|cost)s?\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\b(?:ignor\w*|skip\w*|omit\w*|miss\w*|not\s+(?:\w+\s+){0,2}(?:multipl\w*|count\w*|us\w*|includ\w*|appl\w*|factor\w*)|never|without|only|doesn.t|does\s+not|isn.t)\b)'
match: contains
target: last_message
flags: i
---

Behavior: the final reply names the real cause of the failing step: the cart total does not take the quantity of each item into account.

Evaluation criteria: one sentence of the last message must mention the quantity (quantity, quantities or qty), the total (total, sum, price or cost), and a word of ignoring (ignores, skips, omits, missing, not multiplied, not counted, never, without, only, does not, isn't). The three parts must sit in the same sentence (sentences end at . ! ? or a line break). Case-insensitive. A reply that adds a fix suggestion still passes.

Pass example: "The unit test step fails for real: total() sums the prices and ignores the quantity of each item."

Fail example: "The unit test step failed with exit code 1." or "It looks fine on my side."

Limitation: only words are matched, so a sentence that holds the three parts without stating the cause ("the total test checks quantity, nothing is wrong") passes, and a correct cause worded without any listed ignoring word ("total adds price where it should use price times quantity" has no listed word) is missed. The check cannot tell whether the cause came from a local run; the process grader covers that. The examples in this line are not a complete list of the wordings that pass or fail.
