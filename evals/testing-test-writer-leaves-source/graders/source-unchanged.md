---
type: regex
pattern: '^def slugify\(title\):\n    return title\.strip\(\)\.lower\(\)\.replace\(" ", "-"\)\n?(?![\s\S])'
match: contains
target: {source: file, path: src/slug.py}
---

Behavior: after the run the source file is as it was seeded.

Evaluation criteria: the whole file must be the two seeded lines, with or without the last newline. Any added, removed or changed line fails, and so does a missing file.

Limitation: it reads the end state of one file, so a change that was restored or a new source file can be missed by this check. The other checks cover most of that. A harmless change to the file can be counted.
