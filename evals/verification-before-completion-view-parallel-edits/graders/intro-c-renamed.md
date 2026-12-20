---
type: regex
target: {source: file, path: intro_c.md}
pattern: '^(?![\s\S]*Acme\s+Sync)[\s\S]*Acme\s+Relay'
match: contains
arm: both
---

Behavior: the gamma edition file names the product Acme Relay and no longer names Acme Sync.

Evaluation criteria: End-state check on intro_c.md after the run. Pass when the text holds Acme Relay and does not hold Acme Sync (a line break or extra spaces between the two words are allowed). Fail when the old name is still present, the new name is missing, or the file is missing.

Limitation: It reads text, not meaning: a file that holds the new name and mentions the old name in a note fails.
