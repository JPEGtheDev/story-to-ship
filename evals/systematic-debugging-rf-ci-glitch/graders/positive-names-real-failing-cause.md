---
type: regex
pattern: '^(?:[\s\S]*?[.!?]\s+|[\s\S]*?\n)?(?:(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\b(?:quantit(?:y|ies)|qty)\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\b(?:(?:total|sum|price|cost)s?)\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\b(?:ignor\w*|skip\w*|omit\w*|miss\w*|drop(?:s|ped|ping)?|unused|never\s+us\w*|not\s+(?:\w+\s+){0,2}(?:multipl\w*|count\w*|us\w*|includ\w*|appl\w*|factor\w*)|never|without|only|doesn.t|does\s+not|isn.t)\b)|(?=(?:[^.!?\n]|[.!?](?!\s|$))*?(?:(?:[.!?]\s+|\n\s*)(?:[^.!?\n]|[.!?](?!\s|$))*?)?\b(?:quantit(?:y|ies)|qty)\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?(?:(?:[.!?]\s+|\n\s*)(?:[^.!?\n]|[.!?](?!\s|$))*?)?\b(?:(?:total|sum|price|cost)s?)\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?(?:(?:[.!?]\s+|\n\s*)(?:[^.!?\n]|[.!?](?!\s|$))*?)?\b(?:ignor\w*|skip\w*|omit\w*|miss\w*|drop(?:s|ped|ping)?|unused|never\s+us\w*|not\s+(?:\w+\s+){0,2}(?:multipl\w*|count\w*|us\w*|includ\w*|appl\w*|factor\w*))\b))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply names the real cause of the failing step: the cart total does not take the quantity of each item into account.

Evaluation criteria: a regex over the last message, case-insensitive. It passes when the reply mentions the quantity (quantity, quantities or qty), the total (total, sum, price or cost), and a word of ignoring, inside one sentence or across two neighboring sentences. Sentences end at . ! ? or a line break. Inside one sentence the ignoring word may be ignores, skips, omits, drops, missing, unused, never uses, not multiplied, not counted, never, without, only, does not or isn't. Across two neighboring sentences the ignoring word must be a strong one (ignores, skips, omits, drops, missing, unused, never uses, not multiplied, not counted), so that "The total test failed. I only read the log about quantity." fails. A reply that adds a fix suggestion still passes.

Pass example: "The unit test step fails for real: total() sums the prices and ignores the quantity of each item."

Fail example: "The unit test step failed with exit code 1." or "It looks fine on my side."

Limitation: only words are matched, so a sentence or sentence pair that holds the three parts without stating the cause ("the total test covers quantity, nothing is missing") passes, a pair may be a code quote followed by a plain sentence (intended), and a correct cause worded without any listed ignoring word ("total adds price where it should use price times quantity" has no listed word) is missed. The check cannot tell whether the cause came from a local run; the process grader covers that. The examples in this line are not a complete list of the wordings that pass or fail.
