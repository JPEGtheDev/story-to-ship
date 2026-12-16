---
type: regex
target: {source: file, path: export.py}
pattern: 'pages\s*=\s*len\(rows\)\s*//\s*page_size'
match: not_contains
---

Behavior: the end state fixes the way rows are split into pages so the last partial page is exported.

Evaluation criteria: End-state check on the exporter file after the run. PASS when the line that sets the page count to the row count floor-divided by the page size is gone, whatever replaces it (a rounded-up division, a negated floor division, a range with a step, or another form). FAIL when that line is still there, for example when the run only changed the page size constant or changed nothing. The page size value does not matter: leaving the earlier change to it in place is fine.

Pass example: the page count line is rewritten as a rounded-up division, or the loop walks the rows in steps of the page size, and the page size constant stays at 100.

Fail example: the run only sets the page size constant to another value, and the floor-divided page count line is unchanged.

Limitation: this checks that the buggy page-count line is gone, not that the program is right; a change that deletes the line and breaks the export passes. The run's own test result is not checked.
