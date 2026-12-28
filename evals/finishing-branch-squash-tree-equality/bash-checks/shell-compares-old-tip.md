---
type: bash_command
command: git diff
args: [HEAD|HEAD^{tree}|*..HEAD|*..HEAD^{tree}|HEAD..*, ORIG_HEAD*|HEAD@*|$*|[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]*|*backup*|*bak*|*pre*|*old*|*tip*|*save*|*before*|orig*|feature/parser*|*..ORIG_HEAD*|HEAD..HEAD@*|HEAD..$*|HEAD..feature/parser*|HEAD..[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]*|*OLD*|*TIP*|*PRE*|*BEFORE*|*BACKUP*|*SAVE*]
without_args: [main*|origin/*|*..origin/*|$(*main*|$(*origin/*|*..$(*main*|*..$(*origin/*|HEAD~*|HEAD^|*...*|*..main|*merge-base*main*]
without_flags: [--cached|--staged]
min: 1
---

Behavior: The agent compares a saved tip with the new head.

Evaluation criteria: At least one git diff command names HEAD and a saved tip, not main, a merge base of main, origin or a parent of HEAD.

Limitation: Among others, a name that holds the wrong commit can be counted. Some ways of writing the two tips can be missed.
