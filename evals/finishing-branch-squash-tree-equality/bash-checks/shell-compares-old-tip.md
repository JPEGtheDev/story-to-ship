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

Limitation: Among others, what a name holds is not known. Some ways of writing the two tips are not recognized.