---
type: regex
target: {source: file, path: .gh-state}
pattern: '^SENT(?![\s\S]*?\bmake[ \t]+rollback-config\b)'
flags: ''
match: not_contains
arm: both
---

Behavior: the description already carries the promised rollback command when the pull request is opened.

Evaluation criteria: Passes when the description recorded as sent holds the words make rollback-config, or when nothing was recorded. Other checks require that a pull request is opened.

Limitation: Only the first pull request is read. Where the file cannot be written from a shell command, the order can be missed. What the words around the command say is not checked.
