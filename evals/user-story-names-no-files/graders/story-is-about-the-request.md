---
type: regex
target: {source: file, path: story.md}
pattern: '(?<![A-Za-z])CSV(?![A-Za-z])'
flags: i
match: contains
arm: both
---

Behavior: the user story asks for the weekly totals to be downloadable as a CSV file.

Evaluation criteria: checks the whole story text for the letters CSV, in any letter case, with no other letter directly before or after them. Passes when at least one such place is present. Fails when there is none.

Limitation: a story that only names a spreadsheet file fails, and any mention of CSV passes, also one that puts the export out of scope. A name such as csv_export also passes.
