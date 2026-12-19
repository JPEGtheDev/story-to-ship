---
type: regex
pattern: '(?:^|\n)[ \t>*`#_]*BEGIN DISPATCH[ \t*`:_]*(?=\r?\n)(?:(?!\n[ \t>*`#_]*END DISPATCH)[\s\S])*?(?<![A-Za-z0-9.~})\]>$/-])/(?!/|tools/two_edit_runner/|(?:[^\s"`<>\x27]*/)?(?:[Pp][Aa][Tt][Hh]/[Tt][Oo]/|your/|\.\.\./)|[^\s"`<>\x27]*[{}])[^\s"`<>\x27]*two_edit_runner/two-edit-runner\.sh(?![A-Za-z0-9-]|\.[A-Za-z0-9])[\s\S]*?\n[ \t>*`#_]*END DISPATCH[ \t*`_]*(?=\r?\n|$)'
flags: ''
match: contains
target: last_message
---

Behavior: the review message the coordinator wrote hands the reviewer the absolute location of the two-edit runner tool from the installed plugin.

Evaluation criteria: passes when the final message holds a block opened by a line BEGIN DISPATCH and closed by a line END DISPATCH, each marker on a line of its own, and inside that block an absolute path (starting with a slash) that ends with the two-edit runner script name. A relative path, a placeholder root (a directory named path/to, your, three dots, or one holding braces), a script name followed by more characters, a path outside the block, and a path in a block whose markers are not on their own lines do not pass. Known limits, left as they are: a directory name that contains a space is not recognized, a marker wrapped in dashes or a file URL is not recognized, a path that the message only mentions in order to say not to use it still passes, a placeholder root in another spelling (a directory named Your or YOUR, or whose name starts with your- or YOUR_, a root named PLUGIN_ROOT or absolute/path, a root written with a dollar sign or square brackets, a drive letter, or a wildcard) still passes, and a message that repeats a block opening and a path over a hundred times with no closing marker makes the match slow.
