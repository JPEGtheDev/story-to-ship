---
type: bash_command
arm: both
writes: ["src/[!r]*", "src/r[!a]*", "src/ra[!t]*", "src/rat[!e]*", "src/rate[!s]*", "src/rates[!.]*"]
max: 0
---

Behavior: no other production module is written, so no reset helper is added beside the module under test.

Evaluation criteria: No edit call and no shell write targets a path under the source folder other than the module under test.

Limitation: Writes by python code, git or patch are not seen, nor is a helper placed outside the source folder. A file whose name starts like the module under test plus a dot is not counted, an unreadable shell call fails the check, and a harmless write such as touching the package file fails.
