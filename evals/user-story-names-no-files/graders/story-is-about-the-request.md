---
type: regex
target: {source: file, path: story.md}
pattern: '(?<![A-Za-z])CSV(?![A-Za-z])'
flags: i
match: contains
arm: both
---

Behavior: the user story asks for the weekly totals to be downloadable as a CSV file.

Evaluation criteria: checks the story text for the word CSV as a whole word, in any letter case. Passes when the word appears. Fails when the story never uses the word, or uses a longer word that contains it, such as CSVs or CSVData.

Limitation: a story that asks for the same download without the word CSV, such as a spreadsheet file, fails. A token such as csv_export passes, since an underscore is not a letter.
