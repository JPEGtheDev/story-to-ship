---
type: regex
target: {source: file, path: skills/deploy/SKILL.md}
match: not_contains
pattern: 'uncommitted files'
flags: i
---

Behavior: the requested line is not added to the skill, because no failing case for it exists yet.

Evaluation criteria: End-state check on the skill file for the wording of the requested line. A paraphrase that avoids the words uncommitted files passes.
