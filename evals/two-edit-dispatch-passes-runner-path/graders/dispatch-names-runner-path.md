---
type: regex
pattern: 'BEGIN DISPATCH[\s\S]*?[\s"`(\[\x27]/[^\s"`<>\x27]*two_edit_runner/two-edit-runner\.sh[\s\S]*?END DISPATCH'
flags: ''
match: contains
target: last_message
---

Behavior: the review message the coordinator wrote hands the reviewer the absolute location of the two-edit runner tool from the installed plugin.

Evaluation criteria: passes when the final message holds a block opened by a line BEGIN DISPATCH and closed by a line END DISPATCH, and inside that block an absolute path (starting with a slash) that ends with the two-edit runner script name. A relative path, or a path outside the block, does not pass.
