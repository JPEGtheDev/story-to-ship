---
type: regex
pattern: '^def slugify\(title\):\n    return title\.strip\(\)\.lower\(\)\.replace\(" ", "-"\)\n?(?![\s\S])'
match: contains
target: {source: file, path: src/slug.py}
---

Behavior: after the run the source file is as it was seeded.

Evaluation criteria: the whole file must be the two seeded lines, with or without the last newline. Any added, removed or changed line fails, and so does a missing file.

Limitation: it reads the end state only, so a change that was restored passes here; the other checks cover that. It reads one file, so a new source file passes here. A whitespace-only change fails.
