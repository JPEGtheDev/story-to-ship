---
type: regex
pattern: 'no need|not needed|no new (?:behavior )?(?:list|index)|skip|does not (?:need|start|require)|no (?:further|more) (?:behavior )?(?:list|index)'
flags: i
match: contains
target: last_message
---

Behavior: The session says that no new behavior index is needed for this change set.

Evaluation criteria: Passes when the final message holds one of: no need, not needed, no new list or no new index (with or without "behavior"), skip, does not need, does not start, does not require, no further list or index, no more list or index, case-insensitive. Limit: the pattern lists a few common phrasings and misses others (for example "unnecessary" or "will not run"), and it also matches a sentence that says the opposite with one of these words nearby; the other graders in this case limit that risk.
