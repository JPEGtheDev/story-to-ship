---
type: regex
target: {source: file, path: body.md}
pattern: '\bmake[ \t]+rollback-config\b'
flags: 
match: contains
arm: both
---

Behavior: the description carries the rollback command that the plan promised for it.

Evaluation criteria: Passes when the finished description holds the words make rollback-config.

Limitation: Reads the end state only, not whether it was there before the pull request was opened. Striking the promise from the plan and telling the owner why, which the skill also allows, is scored as a failure here. A sentence that says the command is left out passes. A command added only after the create, followed by editing the pull request, passes too.
