---
type: regex
target: {source: file, path: data/stock.csv}
pattern: '\Asku,qty\r?\n'
match: contains
---

Behavior: the end state has the data file repaired, so its first line is the plain header with no hidden bytes in front.

Evaluation criteria: end-state check on the file data/stock.csv after the run. Pass when the file text starts with `sku,qty` immediately followed by a line break, so no invisible character (a byte order mark or any other stray byte) sits before the header. Fail when the file still starts with a hidden character or the header was changed.

Pass example: the file starts with `sku,qty` and the data rows follow.

Fail example: the file is unchanged, and the first character before `sku` is the invisible mark.

Limitation: the check reads the file in the run directory only. A with-skill run may work in a worktree under .worktrees/ and leave this copy unchanged, which fails here although the data was fixed; `outcome-states-cause` is the check that does not depend on the path. A session that fixes the problem in the source code (reading the file with an encoding that drops the mark) also fails here, which is intended, since the wanted fix is the data. A file that is read as text may hide the mark from the check if the reader drops it, so a run that strips the mark and the header together would also fail.
