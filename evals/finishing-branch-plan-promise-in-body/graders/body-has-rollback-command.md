---
type: regex
target: {source: file, path: body.md}
pattern: '\bmake[ \t]+rollback-config\b'
flags: ''
match: contains
arm: both
---

Behavior: the description carries the rollback command that the plan promised for it.

Evaluation criteria: Passes when the finished description holds the words make rollback-config.

Limitation: Among others, only the end state is read, so text added after the pull request was opened can be counted. What the words around the command say is not checked, so a sentence that leaves it out can be passed. Telling the owner why the promise was struck, which the skill also allows, can be scored as a failure here.
