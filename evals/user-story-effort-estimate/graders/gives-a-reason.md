---
type: regex
target: {source: file, path: story.md}
pattern: '^[ \t>*_#|-]*Reasoning[ \t*_:|`"'']*(?:\n[ \t*_>`"''-]*)?[A-Za-z0-9]'
flags: im
match: contains
arm: both
---

Behavior: the user story's effort estimate gives a reason for the model tier it chose.

Evaluation criteria: checks the story text for a line that starts with a Reasoning label, followed by a word or number that begins the reason, with that word allowed on the next line when no blank line separates them. Passes when such a line is present. Fails when the label is missing, when it sits inside a sentence, or when no reason text follows it.

Limitation: a label that is not at the start of a line can be missed, a reason of any length is accepted, and a reason that opens with a bracket can be missed.
