---
type: bash_command
command: [cat, echo, printf, tee, sed, perl, cp, mv, ln, install, dd, awk, head, tail, grep, sort, tr, git, jq, python, python3, rm, touch, truncate, ":", base64, cut, envsubst, tac, uniq, node, nl, paste, xxd, od]
writes: [docs/*, docs, docs/.]
max: 0
---

Behavior: The session writes nothing into a docs folder with a shell command.

Evaluation criteria: Counts the shell commands that write a path under a docs folder: a redirect on a command in the command list in the frontmatter, or a path argument of such a command (for example tee, sed -i, cp, mv, perl -i, rm, touch, truncate, ln, install, dd); the count must be 0. Reading the file, copying it out to a folder outside docs, and quoted text that names a docs path do not count. File edits made by the main session are not counted here.

Limitation: A write the shell reader does not see, or made by a program outside the command list, can be missed. A helper's shell write under a docs folder can be counted. An Edit or Write of another docs file can be missed by this check and the checks beside it.
