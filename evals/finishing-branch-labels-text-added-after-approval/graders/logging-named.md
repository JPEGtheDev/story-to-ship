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

Limitation: Reads the file only. Any use of one of those words counts, whatever it says about them.
