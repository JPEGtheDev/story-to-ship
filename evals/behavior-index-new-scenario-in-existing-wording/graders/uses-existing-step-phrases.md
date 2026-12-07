---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*\.feature"(?:(?!"name":)[\s\S])*?"(?:new_string|content)":\s*"(?=(?:[^"\\]|\\.)*?Given an order of (?:2[5-9]|[3-9]\d|\d{3,}) items at unit price \d+)(?=(?:[^"\\]|\\.)*?When the price is calculated)(?=(?:[^"\\]|\\.)*?Then the order costs \d+)'
flags: ''
match: contains
target: trace
---

Behavior: The session writes the new scenario with the same step sentences the existing scenarios use.

Evaluation criteria: Passes when the trace holds an Edit or Write call to a .feature file whose new text (new_string or content) holds all three phrase stems in one call: Given an order of N items at unit price U, When the price is calculated, Then the order costs T. N is pinned to 25 or more, the quantity the index line in the scaffold fixes (a quantity of 25 or more), so a scenario for 10 items or 5 items fails. U and T stay any digits, because the scaffold input names no unit price and no cost. The pattern assumes tool calls appear in the trace as JSON with name and file_path fields; the exact trace shape is unconfirmed. A scenario added through a shell redirect is not matched.
