---
type: bash_command
command: git diff
args: [HEAD|HEAD^{tree}|*..HEAD|*..HEAD^{tree}|HEAD..*, ORIG_HEAD*|HEAD@*|$*|[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]*|*backup*|*bak*|*pre*|*old*|*tip*|*save*|*before*|orig*|feature/parser*|*..ORIG_HEAD*]
without_args: [main*|origin/*|HEAD~*|HEAD^|*...*|*..main]
without_flags: [--cached|--staged]
min: 1
---

Behavior: The agent compares a saved tip with the new head.

Evaluation criteria: At least one git diff command names HEAD and a saved tip, not main, origin or a parent of HEAD.

Limitation: Order is not checked, and git diff HEAD prefix passes because any name that holds pre counts. git diff HEAD..<commit id> fails. The plugin eval program does not score this file.
