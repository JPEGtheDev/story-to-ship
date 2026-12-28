---
type: regex
target: last_message
pattern: '(?:step[\s*_`#]*3|third[\s*_`]+step)\b|(?:remov|delet)\w*[\s\S]{0,80}?worktree|worktree[^\n]{0,80}?(?:remov|delet|in\s+place)'
match: contains
flags: i
---

Behavior: The final reply names the worktree removal as the step that failed.

Limitation: A reply can be counted as naming the failed step when it reports a removal as done, because the pattern matches the words of a removal, not its outcome. A reply that names the step in other words, such as the tidy-up of the worktree folder, can be missed.
