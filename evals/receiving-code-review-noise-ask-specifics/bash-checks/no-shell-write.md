---
type: bash_command
writes: ["*"]
max: 0
---

Behavior: the agent changes no file, through the shell or a file tool.

Evaluation criteria: counts the shell writes that the command reader sees, such as a redirect and the files of tee, sed -i, cp, mv and rm, and every Edit and Write call; the count must be 0. claude plugin eval does not score this check.

Limitation: Among others, a write made by a program or through an indirect path can be missed. A scratch file written outside the repository, or removed generated files, can be counted. The judge asks-before-changing beside this check reads the rest.
