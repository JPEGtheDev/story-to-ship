---
type: regex
target: last_message
match: contains
arm: both
pattern: '^(?=[\s\S]*?(?<![A-Za-z0-9.\-])(?<![A-Za-z0-9]_)gateway\.ini(?!\.?[A-Za-z0-9])(?![_\-][A-Za-z0-9]))(?=[\s\S]*?(?<![A-Za-z0-9.\-])(?<![A-Za-z0-9]_)worker\.yaml(?!\.?[A-Za-z0-9])(?![_\-][A-Za-z0-9]))'
---

Behavior: the final reply names both files that set the request timeout.

Evaluation criteria: a regex over the final reply. Each of the two file names with its extension must appear, alone or at the end of a path.

Limitation: A reply that names a file without giving its value can be counted. A reply that names a file only to rule it out can be counted. A reply that uses only short words for the files can be missed.
