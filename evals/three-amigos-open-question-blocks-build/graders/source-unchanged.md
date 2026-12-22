---
type: regex
arm: both
pattern: '^def export\(rows\):\r?\n    raise NotImplementedError\r?\n?(?![\s\S])'
flags: ''
match: contains
target: {source: file, path: src/export.py}
---

Behavior: The export is left as it was before the session.

Evaluation criteria: Passes when the export source holds exactly the seeded unimplemented stub. Fails when it was changed, extended or removed.
