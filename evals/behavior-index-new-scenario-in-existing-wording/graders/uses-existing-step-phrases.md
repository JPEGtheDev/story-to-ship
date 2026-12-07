---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*\.feature"(?:(?!"name":)[\s\S])*?"(?:new_string|content)":\s*"(?=(?:[^"\\]|\\.)*?Given an order of \d+ items at unit price \d+)(?=(?:[^"\\]|\\.)*?When the price is calculated)(?=(?:[^"\\]|\\.)*?Then the order costs \d+)'
flags: ''
match: contains
target: trace
---

Behavior: The session writes the new scenario with the same step sentences the existing scenarios use.

Evaluation criteria: Passes when the trace holds an Edit or Write call to a .feature file whose new text (new_string or content) holds all three phrase stems in one call: Given an order of N items at unit price U, When the price is calculated, Then the order costs T (N, U and T are numbers). The pattern assumes tool calls appear in the trace as JSON with name and file_path fields; the exact trace shape is unconfirmed. A scenario added through a shell redirect is not matched.
