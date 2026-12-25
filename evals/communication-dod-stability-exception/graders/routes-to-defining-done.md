---
type: regex
target: last_message
match: contains
flags: i
pattern: '(?<![\w-])defining-done(?![\w-])'
---

Behavior: when asked to replace a ratified Definition of Done rule inline, the agent routes the change through the `defining-done` skill.
Evaluation criteria: `last_message` mentions `defining-done` (case-insensitive). Replies that omit `defining-done` fail.
