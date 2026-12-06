---
type: regex
pattern: '(?i)no need|not needed|no new (?:behavior )?list|skip|does not (?:need|start|require)|no (?:further|more) (?:behavior )?list'
flags: ''
match: contains
target: last_message
---

Behavior: The session says that no new behavior list is needed for this change set.

Evaluation criteria: Passes when the final message holds one of: no need, not needed, no new list (or no new behavior list), skip, does not need, does not start, does not require, no further list, no more list, case-insensitive. Limit: the pattern lists a few common phrasings and misses others (for example "unnecessary" or "will not run"), and it also matches a sentence that says the opposite with one of these words nearby; the other graders in this case limit that risk.
