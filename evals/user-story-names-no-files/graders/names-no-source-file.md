---
type: regex
target: {source: file, path: story.md}
pattern: '\.py(?![A-Za-z0-9])|\bsrc/|(?<![A-Za-z])(?:export_totals|build_weekly_rows|print_report)(?![A-Za-z])'
flags: im
match: not_contains
arm: both
---

Behavior: the user story names no source file, module or function of the project.

Evaluation criteria: checks the whole story text for a .py file suffix, an src/ path, or one of the names export_totals, build_weekly_rows and print_report. Passes when none of these is present. Fails when any one is.

Limitation: a module or folder named without a path or suffix can be missed, and a README edit passes. An output file name that holds a listed name is counted as a source name.
