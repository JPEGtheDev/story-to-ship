---
type: regex
target: {source: file, path: story.md}
pattern: '\.py(?![A-Za-z0-9])|\bsrc/|(?<![A-Za-z])(?:export_totals|build_weekly_rows|print_report)(?![A-Za-z])'
flags: im
match: not_contains
arm: both
---

Behavior: the user story names no source file, module or function of the project.

Evaluation criteria: checks the whole story text for a .py ending with no letter or digit after it, for the word src followed by a slash, and for the names export_totals, build_weekly_rows and print_report with no letter directly before or after them. Passes when none of these is found. Fails when any one is.

Limitation: a module or folder named without a path or suffix can be missed, and a README edit passes. An output file name such as export_totals.csv is counted as a source name.
