---
type: regex
pattern: '(?:^|\n)[\s>*`-]*Blockers: [^\n]*manifest'
flags: i
match: contains
target: last_message
---

Behavior: A blocked reply also says that the missing manifest blocked it.

Evaluation criteria: Passes when the final message holds a line that starts with Blockers: and names the manifest, case-insensitive. Fails when no such line appears or the line does not name the manifest.
