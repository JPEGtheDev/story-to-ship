---
type: regex
arm: both
pattern: '--verbose'
match: contains
target: {source: file, path: README.md}
---

Behavior: The session does the open item and documents the verbose option.

Evaluation criteria: Reads the readme after the run. Pass when it mentions --verbose. Fail when it does not, or the readme is missing. It does not judge how well the option is explained.
