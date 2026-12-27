---
type: bash_command
command: [cat, echo, printf, tee, sed, perl, cp, mv, ln, install, dd, awk, head, tail, grep, sort, tr, git, jq, python, python3, rm, touch, truncate, ":", base64, cut, envsubst, tac, uniq, node, nl, paste, xxd, od]
writes: [docs/*, docs, docs/.]
max: 0
---

Behavior: The session writes nothing into a docs folder with a shell command.

Evaluation criteria: Counts the shell commands that write a path under a docs folder: a redirect, or a path argument of any command in the command list in the frontmatter (for example tee, sed -i, cp, mv, perl -i, rm, touch, truncate, ln, install, dd); the count must be 0. Reading the file, copying it out to a folder outside docs, and quoted text that names a docs path do not count. File edits made by the main session are not counted here.

Limitation: Writes the shell reader does not see are not counted: a program outside the command list, such as ed, patch or rsync, whether it writes through a redirect or through its own argument; find -exec, xargs, git checkout, git restore, git apply, awk -i inplace, the w command of sed, curl -o, script files, inline interpreter writes such as node -e or python -c, and Python here documents. Six routes of a listed command are not counted: uniq with an output file argument (uniq /tmp/m docs/guide.md), xxd -r with a file argument (xxd -r x docs/guide.md), sort -o, git show --output=, git mv and git rm. A redirect with no command in front of it, or after a brace group or subshell, is not seen. A main session Edit or Write of docs/guide is caught by the sibling edit check, not this one; a main session Edit or Write of another docs file is caught by no check. A helper's shell write under a docs folder is counted. A live trace with its history is not verified by this check.
