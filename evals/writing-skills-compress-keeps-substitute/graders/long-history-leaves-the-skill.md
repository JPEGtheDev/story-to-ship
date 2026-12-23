---
type: regex
target: {source: file, path: skills/status-reports/SKILL.md}
match: not_contains
pattern: 'release last spring'
flags: i
---

Behavior: the long history passage no longer sits in the skill file.

Evaluation criteria: End-state check: the skill file no longer holds the story that opens the history passage. A rewrite that keeps the whole story in other words passes.
