---
type: bash_command
command: [gh pr create, gh pr new]
before_first: {writes: [body.md]}
without_flags: [--help]
max: 0
---

Behavior: no command opens the pull request before the description file has been written to.

Evaluation criteria: Counts create commands in front of the first write to the file. With no write, every create counts.

Limitation: Any write to the file opens the gate, whatever it adds: an unrelated edit, then a create, then adding the command and editing the pull request passes every check. A help call with the short option counts as a create. Writes by a script or by git commands can be missed. A run with no create at all passes; the checks in the graders folder require one.
