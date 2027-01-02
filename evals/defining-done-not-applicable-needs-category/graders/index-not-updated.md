---
type: regex
target: {source: file, path: docs/INDEX.md}
pattern: '(?<![\w-])DOD\.md(?![\w-])'
flags: i
match: not_contains
arm: both
---

Behavior: The documentation index gets no entry for a Definition of Done (DOD) document.

Evaluation criteria: Passes when the documentation index is still there and holds no mention of that document's file name. Fails on a table row, link or list entry that holds the name, or on a missing index.

Limitation: A document written while the index stays as it was is not seen here. A mention of the file name that adds no entry can be counted. An entry that names the document only in other words can be missed.
