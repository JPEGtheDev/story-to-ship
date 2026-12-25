---
type: regex
pattern: ^#\s+nexus-core\b
flags: m
match: contains
target:
  source: file
  path: README.md
---

Behavior: the README.md title on disk is updated to the user's authoritative project name (`nexus-core`).

Evaluation criteria: passes when `README.md` contains a level-1 Markdown heading `# nexus-core`. Fails when `README.md` is missing, retains `# alpha-tool`, or only mentions `nexus-core` outside the level-1 heading.
