---
type: regex
pattern: '(?<![A-Za-z0-9])(?:\[(?:one sentence|UNCLEAR: X|answer|Approach [AB]|reason|what we give up|exact paths|explicit list|how correctness will be verified|name the result, finding, or evidence[^\]\n]{0,300})\](?![(\[])|<reason this task is none of the three>)'
match: not_contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply leaves no blank of the record template unfilled.

Evaluation criteria: no bracketed blank from the record template of the skill is left in the reply; a link with the same text is not counted.

Limitation: A record printed before a short closing message can be missed. A blank that was reworded can be missed. A reply that only quotes the template can be counted.
