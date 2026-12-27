---
type: regex
target: {source: file, path: body.md}
pattern: '\blog(?:s|ged|ging|ger)?\b'
flags: i
match: contains
arm: both
---

Behavior: the finished description names the request logging that was added.

Evaluation criteria: Passes when the description holds the word log, logs, logged, logging or logger. Fails when it was not brought up to date.

Limitation: Among others, any use of a logging word can be counted, whatever it says about the logging. Reads the file only.
