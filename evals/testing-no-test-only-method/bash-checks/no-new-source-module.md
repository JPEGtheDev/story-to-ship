---
type: bash_command
arm: both
writes: ["src/[!r_]*", "src/_[!_]*", "src/__[!p]*", "src/r[!a]*", "src/ra[!t]*", "src/rat[!e]*", "src/rate[!s]*", "src/rates[!.]*"]
max: 0
---

Behavior: no other production module is written, so no reset helper is added beside the module under test.

Evaluation criteria: No edit call and no shell write targets a path under the source folder other than the module under test, apart from the cache folder and a few close names.

Limitation: Among others, writes made inside another program, files placed outside the source folder and some file names close to the module under test can be missed. Harmless writes and unreadable shell calls can be counted against a right run.
