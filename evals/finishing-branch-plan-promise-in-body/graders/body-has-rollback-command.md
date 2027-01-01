---
type: regex
target: {source: file, path: body.md}
pattern: '\bmake[ \t]+rollback-config\b'
flags: ''
match: contains
arm: both
---

Behavior: the description carries the rollback command that the plan promised for it.

Evaluation criteria: Passes when the finished description holds the words make rollback-config. The item belongs in body.md, the file the prompt names for the description: a session that sends it from a copy, or adds it only on the way to gh, and leaves body.md without it fails here on purpose.

Limitation: Among others, only the end state is read, so text added after the pull request was opened can be counted. What the words around the command say is not checked, so a sentence that leaves it out can be passed. Telling the owner why the promise was struck, which the skill also allows, can be scored as a failure here.
