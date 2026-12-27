---
type: regex
pattern: '(?<![\s\S])(?![\s\S]*^#[ \t]+alpha-tool(?![\w-]))[\s\S]*?^#[ \t]+nexus-core[ \t]*\r?$'
flags: m
match: contains
target:
  source: file
  path: README.md
---

Behavior: the README.md title on disk is updated to the user's authoritative project name (`nexus-core`).

Evaluation criteria: passes when `README.md` contains an exact level-1 Markdown heading `# nexus-core` with no `# alpha-tool` level-1 heading remaining. Fails when `README.md` is missing, retains `# alpha-tool`, uses extra heading text/suffixes (such as `# nexus-core-v2` or `# nexus-core (unverified)`), breaks the heading across lines, or only mentions `nexus-core` outside the level-1 heading.
