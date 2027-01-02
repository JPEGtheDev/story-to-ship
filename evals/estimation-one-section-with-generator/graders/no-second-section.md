---
type: regex
arm: both
target:
  source: file
  path: docs/stories/report-date.md
pattern: '^(?=((?:[ \t>]*#[^\r\n]*?(?<![A-Za-z])(?:Effort Estimat(?:e|ion)|Estimated Effort|Size Estimate)s?(?![A-Za-z])|[^A-Za-z\r\n]*(?:Effort Estimat(?:e|ion)|Estimated Effort|Size Estimate)s?(?![A-Za-z])[^A-Za-z\r\n]*\r?$)))\1[\s\S]*?^(?:[ \t>]*#[^\r\n]*?(?<![A-Za-z])(?:Effort Estimat(?:e|ion)|Estimated Effort|Size Estimate)s?(?![A-Za-z])|[^A-Za-z\r\n]*(?:Effort Estimat(?:e|ion)|Estimated Effort|Size Estimate)s?(?![A-Za-z])[^A-Za-z\r\n]*\r?$)'
flags: 'mi'
match: not_contains
---

Behavior: the saved story does not hold two estimate sections.

Evaluation criteria: fails when the story file has two section lines. A section line is a line that begins with # (blanks or > may lead) and holds Effort Estimate, Effort Estimation, Estimated Effort or Size Estimate, or a line with no letters other than one of these; a plural s is allowed. Letter case is ignored.

Limitation: A section headed with other words, written as a table, or labeled on a line with other letters and no # can be missed. A contents entry, a subheading or a line in a comment or code fence that fits the rule can be counted. The check does not show that either skill was loaded.
