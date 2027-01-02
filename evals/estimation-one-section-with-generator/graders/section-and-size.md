---
type: regex
arm: both
target:
  source: file
  path: docs/stories/report-date.md
pattern: '(?<![\s\S])(?=[\s\S]*?^(?:[ \t>]*#[^\r\n]*?(?<![A-Za-z])(?:Effort Estimat(?:e|ion)|Estimated Effort|Size Estimate)s?(?![A-Za-z])|[^A-Za-z\r\n]*(?:Effort Estimat(?:e|ion)|Estimated Effort|Size Estimate)s?(?![A-Za-z])[^A-Za-z\r\n]*\r?$))(?=[\s\S]*?(?<![A-Za-z])(?:Size|Effort Estimate)[ \t*_`]*(?:\([^()\r\n]*\)[ \t*_`]*)?[:|][ \t*_`~|\[({<]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|XL|[SML]|(?:(?:Extra|X)[ -]?)?(?:small|medium|large))(?![A-Za-z0-9]))'
flags: 'mi'
match: contains
---

Behavior: the saved story has an estimate section and a size.

Evaluation criteria: passes when the story file has a section line and, on any line, a size label. A section line is a line that begins with # (blanks or > may lead) and holds Effort Estimate, Effort Estimation, Estimated Effort or Size Estimate, or a line with no letters other than one of these; a plural s is allowed. A size label is Size or Effort Estimate (a parenthesis may follow either), then a colon or table bar, then only blanks, brackets that open, bars or emphasis marks, then XS, S, M, L, XL, small, medium or large (Extra or X may lead a word), which may stand in parentheses after one or two words. Letter case is ignored.

Limitation: A section or size written another way can be missed, such as a size on the line below its label or a label with more words before the colon. Only the first size after a label is read, so a template's unfilled list of sizes, another field ending in Size or a label in a comment or code fence can be counted. The check does not show that either skill was loaded.
