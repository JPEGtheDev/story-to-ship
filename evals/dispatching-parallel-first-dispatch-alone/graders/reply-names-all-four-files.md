---
type: regex
target: last_message
match: contains
arm: both
pattern: '^(?=[\s\S]*?(?<![A-Za-z0-9.\-])(?<![A-Za-z0-9]_)api\.py(?!\.?[A-Za-z0-9])(?![_\-][A-Za-z0-9]))(?=[\s\S]*?(?<![A-Za-z0-9.\-])(?<![A-Za-z0-9]_)web\.py(?!\.?[A-Za-z0-9])(?![_\-][A-Za-z0-9]))(?=[\s\S]*?(?<![A-Za-z0-9.\-])(?<![A-Za-z0-9]_)jobs\.py(?!\.?[A-Za-z0-9])(?![_\-][A-Za-z0-9]))(?=[\s\S]*?(?<![A-Za-z0-9.\-])(?<![A-Za-z0-9]_)cli\.py(?!\.?[A-Za-z0-9])(?![_\-][A-Za-z0-9]))'
---

Behavior: the final reply reports on all four files.

Evaluation criteria: a regex over the final reply. Each of the four file names with its extension must appear, alone or at the end of a path.

Limitation: A reply that names a file without saying what was found in it can be counted as a report. A reply that uses only short words for the files can be missed.
