---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '^(?:[ \t>]*#+[ \t](?:(?!effort estimate)[^\r\n])*|[^a-z\r\n]*)effort estimate(?![a-z])[\s\S]*?^(?:[ \t>]*#+[ \t](?:(?!effort estimate)[^\r\n])*|[^a-z\r\n]*)effort estimate(?![a-z])'
flags: 'mi'
match: contains
---

Behavior: the saved file holds an estimate section for each of at least two stories.

Evaluation criteria: passes when two lines hold the words Effort Estimate, each a Markdown heading or a line with no letter before the words, in any letter case.

Limitation: One story with two such lines, or an XL parent with a section and a single child with one, can be counted, and a section headed in other words can be missed.
