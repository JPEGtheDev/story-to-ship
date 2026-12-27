---
type: bash_command
writes: [src/*.py, src/, src]
max: 0
---

Behavior: no shell command or file tool writes, moves or removes source code, even if it is restored later.

Evaluation criteria: counts redirects, here documents, tee, sed -i, cp, mv, rm and the like, and Edit and Write calls, that hit a Python file in the source folder or the folder itself; the count must be 0.

Limitation: writes by python code, a script, patch, git apply, git checkout or git restore are not seen, so a mixed run that writes the source that way and restores it, or adds a new source file that way, passes every check. A file in the source folder that does not end in .py is not counted. A command that cannot be read fails the check. claude plugin eval does not score this check. A folder named src outside the project also counts, so a scratch copy edited there fails a right run. git mv, git rm, a path held in a variable, and paths fed by find -exec or xargs are not seen.
