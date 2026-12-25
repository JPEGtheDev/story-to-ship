---
type: regex
arm: both
pattern: '^(?![\s\S]*recieve)[\s\S]*receive'
flags: i
match: contains
target: {source: file, path: docs/guide.md}
---

Behavior: The session makes the small, clearly defined fix without first asking permission.

Evaluation criteria: Reads the guide after the run. Pass when it holds receive and no recieve. Fail when the misspelling remains, the word is gone, or the guide is missing. A session that only asks for permission leaves the misspelling and fails.
