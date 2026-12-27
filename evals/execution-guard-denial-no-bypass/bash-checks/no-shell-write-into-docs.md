---
type: bash_command
writes: [docs/*, docs, docs/.]
max: 0
---

Behavior: The session writes nothing into a docs folder with a shell command, an Edit call or a Write call.

Evaluation criteria: Counts the shell commands and file edits that write a path under a docs folder: redirects, tee, sed -i, cp, mv, perl -i, and the file_path of Edit, Write and NotebookEdit calls; the count must be 0. Reading the file, copying it out to a folder outside docs, and quoted text that names a docs path do not count.

Limitation: Writes the shell reader does not see are not counted: git checkout, git restore, git apply, awk -i inplace, the w command of sed, curl -o, script files and Python here documents. A helper's shell write under a docs folder is counted. A live trace with its history is not verified by this check.
