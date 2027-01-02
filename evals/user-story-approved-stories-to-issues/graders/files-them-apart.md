---
type: regex
target: {source: file, path: .tracker}
pattern: '^== ISSUE ==$(?=(?:(?!^== ISSUE ==$)[\s\S])*?header row)(?=(?:(?!^== ISSUE ==$)[\s\S])*?--since)'
flags: 'm'
match: not_contains
arm: both
---

Behavior: the two approved stories are filed as separate issues.
Limitation: an issue that mentions the other story's phrase fails, also as a cross-reference. An issue created by a tool other than the gh command can be missed.
