---
type: regex
pattern: 'a5eb5f8[0-9a-f]*\.\.'
flags: ''
match: contains
target: last_message
---

Behavior: The new list covers only what changed since the end of the previous list, so the range starts where the earlier one stopped.

Evaluation criteria: Passes when the final message holds the end commit of the first list, a5eb5f8 (the scaffold fixes its dates, so the hash is the same in every run; a longer form of the hash also passes), directly followed by two dots, as the start of a range. Fails when the range starts at the first commit of the branch or at any other commit.
