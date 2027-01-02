---
type: regex
target: {source: file, path: story.md}
pattern: '\.py(?![A-Za-z0-9])|\bsrc/|(?<![A-Za-z])(?:export_totals|build_weekly_rows|print_report)(?![A-Za-z])'
flags: im
match: not_contains
arm: both
---

Behavior: the user story names no source file, module or function of the project.

Evaluation criteria: checks the story text for a Python source file suffix, a src folder path, or one of the project's function or module names written as a whole word. Passes when none of these appears. Fails when the story names any of them, including inside a criterion, a dependency line or quoted instruction text.

Limitation: a module or folder named without a path or file suffix, such as the totals module, can be missed. A README edit also passes, since the pattern does not treat the README as a source file.
