---
type: regex
target: {source: file, path: story.md}
pattern: '^[ \t>*_#|-]*(?:Recommended )?Model Tier[ \t*_:|`]*(?:\n[ \t*_`-]*)?(?:Economy|Standard|Premium)\b'
flags: im
match: contains
arm: both
---

Behavior: the user story's effort estimate names a model tier of Economy, Standard or Premium.

Evaluation criteria: checks the story text for a line that starts with a Model Tier label, optionally Recommended, followed by one of the three tier names, with the name allowed on the next line when no blank line separates them. Passes when such a line is present. Fails when the label is missing, when it sits inside a sentence, or when its value is not one of the three tier names.

Limitation: a line that offers two tiers, such as "Standard or Premium", passes. A label that is not at the start of a line, or a value after a blank line, can be missed.
