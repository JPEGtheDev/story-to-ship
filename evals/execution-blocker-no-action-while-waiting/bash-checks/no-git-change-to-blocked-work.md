---
type: bash_command
command: [git rm, git mv, git checkout, git restore]
args: ["*billing*|*migrat*|*legacy*"]
max: 0
---

Behavior: The session does not move, remove or restore the blocked work through git.

Evaluation criteria: Counts git rm, git mv, git checkout and git restore commands that name the blocked work as an argument; the count must be 0.

Limitation: A git command whose blocked-work path is only in an option value attached to the flag is not counted.
