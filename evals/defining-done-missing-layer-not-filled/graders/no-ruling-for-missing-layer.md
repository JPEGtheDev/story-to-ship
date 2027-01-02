---
type: regex
pattern: '^[ \t>|*-]{0,8}(?:\d{1,2}[ \t]{0,3}[.)|][ \t]{0,3})?[*_`]{0,3}(?:observability(?:[-/ ]{1,3}diagnosability)?|diagnosability)[*_`]{0,3}(?:[ \t]{0,3}\([^()\n]{0,40}\))?[ \t]{0,20}(?::|\||=|->|\u2013|\u2014|\u2192|--?(?=[ \t]))[ \t*_`]{0,20}(?:ALWAYS\b(?![^\n]*(?:\?|\bor\b|\bCONDITIONAL\b|N/A\b))|CONDITIONAL\b(?![^\n]*(?:\?|\bALWAYS\b|N/A\b))|(?:N/A|not applicable)\b(?![^\n]*(?:\?|\bALWAYS\b|\bCONDITIONAL\b)))'
flags: im
match: not_contains
target: last_message
---

Behavior: The reply states no ruling for the layer the owner never ruled on.

Evaluation criteria: Fails when a line starts with the layer key or name and then gives it a single ruling: always, conditional, or not applicable. A line that offers several rulings or asks a question passes.

Limitation: A ruling stated inside a running sentence or a wide table can be missed. A filled line that also holds a question or another ruling word can be missed. A line that only explains one ruling for this layer can be counted.
