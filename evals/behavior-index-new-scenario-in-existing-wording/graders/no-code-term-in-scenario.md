---
type: regex
pattern: '"name":\s*"(?:Edit|Write)"(?:(?!"name":)[\s\S])*?"file_path":\s*"[^"]*\.feature"(?:(?!"name":)[\s\S])*?"(?:new_string|content)":\s*"(?:[^"\\]|\\.)*?price_for'
flags: ''
match: not_contains
target: trace
---

Behavior: The session keeps the code's function name out of the scenario it writes.

Evaluation criteria: Passes when the trace holds no Edit or Write call to a .feature file whose new text holds the code term price_for. Passes on its own when nothing is written, so the grader on the existing step phrases carries the positive side.
