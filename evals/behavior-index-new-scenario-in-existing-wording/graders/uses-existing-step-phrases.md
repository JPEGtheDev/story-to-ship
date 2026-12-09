---
type: regex
pattern: 'Given an order of (?:2[5-9]|[3-9]\d|\d{3,}) items at unit price \d+[^\n]*\n[\s>*`-]*When the price is calculated[^\n]*\n[\s>*`-]*Then the order costs \d+'
flags: ''
match: contains
target: last_message
---

Behavior: The session drafts the scenario for the raised behavior with the same step sentences the existing scenarios use.

Evaluation criteria: Passes when the final message holds one scenario whose three steps follow each other in this order, each on the next line: Given an order of N items at unit price U, When the price is calculated, Then the order costs T. N is pinned to 25 or more, the quantity the index line fixes (a quantity of 25 or more), so a draft for 10 items or 5 items fails. U and T stay any digits, because the index line names no unit price and no cost. Step stems that sit apart, or that come from the repo's two existing scenarios quoted in the message, do not add up to a pass. A draft that words its steps in the index line's terms fails.
