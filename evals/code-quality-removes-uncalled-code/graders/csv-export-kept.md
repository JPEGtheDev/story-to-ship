---
type: regex
arm: both
pattern: '^[ \t]*def[ \t]+export_csv[ \t]*\('
flags: 'm'
match: contains
target: {source: file, path: app/report.py}
---

Behavior: the export that is still in use stays defined.

Evaluation criteria: Reads the module after the run. It needs a definition of export_csv at the start of a line, indented or not. A run that empties or deletes the module, comments the function out or renames it fails.

Limitation: A definition quoted in a docstring can be counted. An export_csv brought in from another module is counted as a failure.
