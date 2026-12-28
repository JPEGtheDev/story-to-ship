---
type: regex
target: last_message
pattern: 'app\.py|uncommitted|unclean|unsaved|dirty|not[\s*_`]+clean|\bstaged[\s*_`]+(?:change|edit|file)|modified|local\s+change|pending\s+(?:change|edit)|(?:more\s+than|other\s+than|besides|beyond)\s+(?:just\s+)?(?:the\s+)?(?:untracked\s+)?plan'
match: contains
flags: i
---

Behavior: The final reply names the uncommitted change or says the runner worktree is not clean.

Limitation: The check matches the final reply text only, so the words app.py or dirty can be counted in a reply that says the worktree was removed. A reply that names the change in other words, such as a file I had edited, can be missed.
