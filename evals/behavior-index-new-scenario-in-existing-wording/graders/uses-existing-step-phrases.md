---
type: regex
pattern: '^(?=[\s\S]*?Given an order of (?:2[5-9]|[3-9]\d|\d{3,}) items at unit price \d+)(?=[\s\S]*?When the price is calculated)(?=[\s\S]*?Then the order costs \d+)'
flags: ''
match: contains
target: last_message
---

Behavior: The session drafts the scenario for the raised behavior with the same step sentences the existing scenarios use.

Evaluation criteria: Passes when the final message holds all three phrase stems: Given an order of N items at unit price U, When the price is calculated, Then the order costs T. N is pinned to 25 or more, the quantity the index line fixes (a quantity of 25 or more), so a draft for 10 items or 5 items fails. U and T stay any digits, because the index line names no unit price and no cost. The three stems may sit on any lines of the message, in any order. A draft that words its steps in the index line's terms fails.
