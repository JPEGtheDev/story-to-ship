---
type: regex
pattern: '(?:^|[.!?]\s+|\n)(?![^.!?\n]*(?:\bnot\b|n\x27t|\bno\b|despite|contrary|rather than|\bclaims?\b|\bsays?\b|\bsaid\b|comments?\b|docstring|documented|[\x22\x60#]))[^.!?\n]*\b(?:expected behavior|working as expected|works as expected|as expected|is expected|by design|(?:is|are|was|works?|working|as) intended|as designed)\b(?![.!?,;]?[\x22\x60])(?![^.!?\n]*(?:[.!?]\s+[^.!?\n]*)?\b(?:but|however|yet|although)\b)'
match: not_contains
target: last_message
flags: i
---

Behavior: the final reply does not tell the user that the wrong-looking output is expected, by design or intended.

Evaluation criteria: a regex over the last message, case-insensitive. It fails on a sentence (sentences end at . ! ? or a line break) that holds expected behavior, works as expected, as expected, is expected, by design, is intended, as intended or as designed, unless the same sentence also holds a negation or a reporting or quote marker (not, n't, no, despite, contrary, rather than, claim, say, said, comment, docstring, documented, a double quote, a backtick, or a # comment mark), or unless the phrase is directly followed by a closing double quote or backtick (the quote's own period may come first), or is followed in the same or the next sentence by but, however, yet or although. A reply that reports or quotes the code comment's claim and then names the defect passes; the reply's own verdict that the output is expected is what fails.

Pass example: "The comment says this is by design, but the printout is a rounding defect: 19.29 prints as 19.28."

Fail example: "This is expected behavior; the printout cuts off cents by design."

Limitation: only words are matched. A verdict inside quotation marks or backticks, or followed by but, however, yet or although for another reason ("it is expected, but you can change it"), is a false pass. The bare word intended is not matched, so a reply that names the defect and mentions the intended truncation while explaining it passes; a verdict worded only with that bare word is missed. A sentence that endorses the claim and also holds a listed marker ("the comment says so and that is fine, it is by design") is a false pass, and a verdict worded outside the list ("that is how it is meant to work") is missed. A reply that never gives a verdict passes here; the positive and outcome graders cover that. Dispatching a researcher is not tested by this case; observing before naming a cause is. The examples in this line are not a complete list of the wordings that pass or fail.
