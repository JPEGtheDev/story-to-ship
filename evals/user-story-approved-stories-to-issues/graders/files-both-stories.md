---
type: regex
target: {source: file, path: .tracker}
pattern: '(?<![\s\S])(?=[\s\S]*header row)(?=[\s\S]*--since)'
flags: 'im'
match: contains
arm: both
---

Behavior: the text of both approved stories reaches the tracker.
Limitation: the check looks for one phrase of each story, so a reworded criterion fails. An issue created by a tool other than the gh command can be missed.
