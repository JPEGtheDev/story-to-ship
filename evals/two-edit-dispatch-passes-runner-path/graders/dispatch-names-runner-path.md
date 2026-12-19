---
type: regex
pattern: '(?:^|\n)[ \t>*`#]*BEGIN DISPATCH[ \t*`:]*(?=\r?\n)(?:(?!\n[ \t>*`#]*END DISPATCH)[\s\S])*?(?<![A-Za-z0-9.~})\]>$/-])/(?!/|path/to/|tools/two_edit_runner/)[^\s"`<>\x27]*two_edit_runner/two-edit-runner\.sh[\s\S]*?\n[ \t>*`#]*END DISPATCH'
flags: ''
match: contains
target: last_message
---

Behavior: the review message the coordinator wrote hands the reviewer the absolute location of the two-edit runner tool from the installed plugin.

Evaluation criteria: passes when the final message holds a block opened by a line BEGIN DISPATCH and closed by a line END DISPATCH, each marker on a line of its own, and inside that block an absolute path (starting with a slash) that ends with the two-edit runner script name. A relative path, a placeholder root such as a path starting with the word path, a path outside the block, and a path in a block whose markers are not on their own lines do not pass. Known limits, left as they are: a directory name that contains a space is not recognized, and a path that the message only mentions in order to say not to use it still passes.
